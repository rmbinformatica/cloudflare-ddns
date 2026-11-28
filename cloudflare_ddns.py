#!/usr/bin/env python3
# -*- coding: utf-8 -*-
#
# Cloudflare DDNS
#
# A lightweight, multi-account and dual-stack Dynamic DNS
# updater for Cloudflare.
#
# Author: Renato Monteiro Batista
# GitHub: https://github.com/renatomb
#
# Maintained by RMB Informática
# Website: https://rmbinformatica.com
# Repository: https://github.com/rmbinformatica/cloudflare-ddns
#
# SPDX-License-Identifier: MIT
# See the LICENSE file for license information.
#

"""Lightweight Dynamic DNS updater for Cloudflare."""

__author__ = "Renato Monteiro Batista"
__maintainer__ = "rmbinformatica.com"
__license__ = "MIT"
__version__ = "1.2.0"
__url__ = "https://github.com/rmbinformatica/cloudflare-ddns"

import argparse
import configparser
import ipaddress
import logging
import math
import os
import re
from pathlib import Path

import requests

API_BASE = "https://api.cloudflare.com/client/v4"
IP_SERVICES = {
    4: ("https://api.ipify.org?format=json", "https://ipinfo.io/json"),
    6: ("https://api6.ipify.org?format=json", "https://ipv6.seeip.org/jsonip"),
}
LOG = logging.getLogger("cloudflare_ddns")


class DDNSError(Exception):
    """An operational error safe to report without exposing credentials."""


class CloudflareHTTPError(DDNSError):
    def __init__(self, status, codes=()):
        self.status = status
        self.codes = tuple(codes)
        hints = {
            401: "Check the API token or Global API Key",
            403: "Check credentials, DNS permissions, zone scope and token restrictions",
            404: "Check the zone and DNS record identifiers",
            429: "API rate limit exceeded; try again later",
        }
        detail = hints.get(status, "Check the API request and configuration")
        suffix = f" (Cloudflare codes: {', '.join(map(str, codes))})" if codes else ""
        super().__init__(f"HTTP status {status}: {detail}{suffix}")


def error_codes(payload):
    errors = payload.get("errors") if isinstance(payload, dict) else None
    return [e["code"] for e in errors
            if isinstance(e, dict) and type(e.get("code")) is int
            ] if isinstance(errors, list) else []


def required(section, key):
    value = section.get(key, "").strip()
    if not value:
        raise DDNSError(f"Missing configuration option: {key}")
    return value


def secret(section, key):
    """Resolve a literal credential or the name of an environment variable."""
    value = section.get(key, "").strip()
    env = section.get(key + "_env", "").strip()
    if value and env:
        raise DDNSError(f"Set only {key} or {key}_env")
    if env:
        value = os.environ.get(env, "").strip()
        if not value:
            raise DDNSError(f"Environment variable for {key} is missing or empty")
    if value and ("\r" in value or "\n" in value):
        raise DDNSError(f"Invalid credential format: {key}")
    return value


def auth_headers(section):
    token = secret(section, "api_token")
    if token:
        return {"Authorization": f"Bearer {token}"}
    email = secret(section, "x_auth_email")
    key = secret(section, "x_auth_key")
    if email and key:
        LOG.warning("Legacy Global API Key authentication; prefer a scoped API token")
        return {"X-Auth-Email": email, "X-Auth-Key": key}
    raise DDNSError("Configure api_token or api_token_env, or legacy email and key")


def record_type(name, section):
    explicit = section.get("record_type", "").strip().upper()
    if explicit:
        if explicit not in ("A", "AAAA"):
            raise DDNSError("record_type must be A or AAAA")
        return explicit
    if name.lower().endswith("ipv4"):
        return "A"
    if name.lower().endswith("ipv6"):
        return "AAAA"
    raise DDNSError("Set record_type or end the section name with ipv4/ipv6")


def validated_ip(value, version, public=False):
    if not isinstance(value, str):
        raise DDNSError("Invalid IP address")
    try:
        address = ipaddress.ip_address(value.strip())
    except ValueError:
        raise DDNSError("Invalid IP address") from None
    if address.version != version or "%" in value:
        raise DDNSError(f"Expected IPv{version} address")
    if public and (
        not address.is_global or address.is_multicast or address.is_reserved
        or address.is_loopback or address.is_link_local
        or getattr(address, "ipv4_mapped", None) is not None
    ):
        raise DDNSError("Discovered address is not a public unicast IP")
    return address


def http_json(session, method, url, timeout, **kwargs):
    """Never expose request headers, URLs or response bodies in error logs."""
    try:
        response = session.request(
            method, url, timeout=timeout, allow_redirects=False, **kwargs
        )
    except requests.RequestException as exc:
        raise DDNSError(f"HTTP request failed ({type(exc).__name__})") from None
    if not 200 <= response.status_code < 300:
        try:
            codes = error_codes(response.json())
        except ValueError:
            codes = []
        raise CloudflareHTTPError(response.status_code, codes)
    try:
        payload = response.json()
    except ValueError:
        raise DDNSError("Invalid JSON response") from None
    if not isinstance(payload, dict):
        raise DDNSError("Unexpected JSON response")
    return payload


def discover_ip(session, version, timeout):
    for url in IP_SERVICES[version]:
        try:
            payload = http_json(session, "GET", url, timeout)
            return validated_ip(payload.get("ip"), version, public=True)
        except DDNSError as exc:
            LOG.debug("IPv%d discovery provider failed: %s", version, exc)
    raise DDNSError(f"Could not discover a valid public IPv{version} address")


def cloudflare_request(session, method, url, headers, timeout, result_type=dict, **kwargs):
    payload = http_json(session, method, url, timeout, headers=headers, **kwargs)
    if payload.get("success") is not True:
        codes = error_codes(payload)
        raise DDNSError("Cloudflare API rejected the request"
                        + (f" (codes: {', '.join(map(str, codes))})" if codes else ""))
    result = payload.get("result")
    if not isinstance(result, result_type):
        raise DDNSError("Unexpected Cloudflare result")
    return result


def dns_name(value):
    if not isinstance(value, str) or not value.strip():
        raise DDNSError("Invalid DNS record name")
    try:
        return value.strip().rstrip(".").encode("idna").decode("ascii").lower()
    except UnicodeError:
        raise DDNSError("Invalid DNS record name") from None


def list_records(session, zone_id, host, kind, headers, timeout):
    """Find exact name/type matches, following all result pages."""
    url = f"{API_BASE}/zones/{zone_id}/dns_records"
    records = []
    page = 1
    while True:
        payload = http_json(session, "GET", url, timeout, headers=headers,
                            params={"name.exact": host, "type": kind,
                                    "page": page, "per_page": 100})
        if payload.get("success") is not True:
            codes = error_codes(payload)
            raise DDNSError("Cloudflare rejected the DNS lookup"
                            + (f" (codes: {', '.join(map(str, codes))})" if codes else ""))
        batch = payload.get("result")
        if not isinstance(batch, list):
            raise DDNSError("Invalid DNS lookup result")
        for record in batch:
            if (not isinstance(record, dict)
                    or record.get("type") != kind
                    or dns_name(record.get("name")) != host
                    or not isinstance(record.get("id"), str)
                    or not re.fullmatch(r"[0-9a-fA-F]{32}", record["id"])):
                raise DDNSError("Unexpected DNS record in lookup result")
            records.append(record)
        info = payload.get("result_info")
        if info is None:
            if len(batch) >= 100:
                raise DDNSError("Missing DNS lookup pagination information")
            break
        if not isinstance(info, dict):
            raise DDNSError("Invalid DNS lookup pagination information")
        pages = info.get("total_pages")
        if pages is None and len(batch) < 100:
            break
        if type(pages) is not int or pages < 0:
            raise DDNSError("Invalid DNS lookup pagination information")
        if page >= pages:
            break
        if not batch:
            raise DDNSError("Incomplete DNS lookup")
        page += 1
    return records


def update_record(session, name, section, ip_cache, timeout, dry_run=False,
                  create_record=False):
    kind = record_type(name, section)
    version = 4 if kind == "A" else 6
    zone_id = required(section, "zone_id")
    record_id = section.get("record_id", "").strip()
    if not re.fullmatch(r"[0-9a-fA-F]{32}", zone_id):
        raise DDNSError("zone_id must be 32 hexadecimal characters")
    if record_id and not re.fullmatch(r"[0-9a-fA-F]{32}", record_id):
        raise DDNSError("record_id must be 32 hexadecimal characters or empty")
    host = dns_name(required(section, "host_record"))
    headers = auth_headers(section)
    collection_url = f"{API_BASE}/zones/{zone_id}/dns_records"
    if version not in ip_cache:
        ip_cache[version] = discover_ip(session, version, timeout)
    address = ip_cache[version]

    current = None
    if record_id:
        try:
            current = cloudflare_request(
                session, "GET", f"{collection_url}/{record_id}", headers, timeout
            )
        except CloudflareHTTPError as exc:
            if not create_record or not (
                exc.status == 404 or (exc.status == 400 and 81044 in exc.codes)
            ):
                raise
            LOG.warning("[%s] Configured record ID not found; checking name and type", name)

    if current is None:
        matches = list_records(session, zone_id, host, kind, headers, timeout)
        if len(matches) > 1:
            raise DDNSError("Multiple matching DNS records; configure the exact record_id")
        if matches:
            current = matches[0]
            record_id = current["id"]
            LOG.info("[%s] Resolved record_id = %s", name, record_id)
        else:
            if not create_record:
                raise DDNSError("DNS record not found; use --create-record to create it")
            if dry_run:
                LOG.info("[%s] %s would be created (%s %s, DNS only)", name, host, kind, address)
                return "dry-run"
            # New records use automatic TTL and DNS only. Existing settings are untouched.
            result = cloudflare_request(
                session, "POST", collection_url, headers, timeout,
                json={"name": host, "type": kind, "content": str(address),
                      "ttl": 1, "proxied": False}
            )
            new_id = result.get("id")
            if (not isinstance(new_id, str)
                    or not re.fullmatch(r"[0-9a-fA-F]{32}", new_id)
                    or result.get("type") != kind or dns_name(result.get("name")) != host
                    or validated_ip(result.get("content"), version) != address):
                raise DDNSError("Cloudflare response did not confirm the requested creation")
            LOG.info("[%s] %s created (%s %s); record_id = %s", name, host, kind,
                     address, new_id)
            return "created"

    url = f"{collection_url}/{record_id}"
    if current.get("id") != record_id or current.get("type") != kind:
        raise DDNSError("Cloudflare record ID or type does not match configuration")
    if dns_name(current.get("name")) != host:
        raise DDNSError("Cloudflare record name does not match configuration")
    old_address = validated_ip(current.get("content"), version)
    if old_address == address:
        LOG.info("[%s] %s unchanged (%s)", name, host, address)
        return "unchanged"
    if dry_run:
        LOG.info("[%s] %s would change: %s -> %s", name, host, old_address, address)
        return "dry-run"

    # PATCH only the address; preserve proxy, TTL and other record properties.
    result = cloudflare_request(
        session, "PATCH", url, headers, timeout, json={"content": str(address)}
    )
    if (result.get("id") != record_id or result.get("type") != kind
            or dns_name(result.get("name")) != host
            or validated_ip(result.get("content"), version) != address):
        raise DDNSError("Cloudflare response did not confirm the requested update")
    LOG.info("[%s] %s updated: %s -> %s", name, host, old_address, address)
    return "updated"


def positive_timeout(value):
    try:
        timeout = float(value)
    except ValueError:
        raise argparse.ArgumentTypeError("timeout must be a positive number") from None
    if not math.isfinite(timeout) or timeout <= 0:
        raise argparse.ArgumentTypeError("timeout must be a positive finite number")
    return timeout


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-c", "--config", type=Path, default=Path("config.ini"))
    parser.add_argument("-s", "--section", action="append",
                        help="Update only this section; repeat to select multiple")
    parser.add_argument("--timeout", type=positive_timeout, default=10.0,
                        help="HTTP connect/read timeout in seconds (default: 10)")
    parser.add_argument("--dry-run", action="store_true", help="Never write DNS records")
    parser.add_argument("--create-record", action="store_true",
                        help="Create a missing DNS record after an exact lookup")
    parser.add_argument("--log-file", type=Path, help="Also append logs to this file")
    parser.add_argument("-v", "--verbose", action="store_true")
    parser.add_argument("--version", action="version", version=__version__)
    return parser.parse_args(argv)


def run(args, session):
    config = configparser.ConfigParser(interpolation=None)
    try:
        with args.config.open(encoding="utf-8-sig") as stream:
            config.read_file(stream)
    except (OSError, UnicodeError, configparser.Error):
        LOG.error("Could not read configuration file: %s", args.config)
        return 2

    sections = list(dict.fromkeys(args.section or config.sections()))
    if not sections:
        LOG.error("No DNS record sections configured")
        return 2
    if any(not config.has_section(name) for name in sections):
        LOG.error("One or more requested sections do not exist")
        return 2

    ip_cache = {}
    failures = 0
    for name in sections:
        try:
            update_record(session, name, config[name], ip_cache,
                          args.timeout, args.dry_run, args.create_record)
        except DDNSError as exc:
            LOG.error("[%s] %s", name, exc)
            failures += 1
    LOG.info("Completed: %d successful, %d failed", len(sections) - failures, failures)
    return 1 if failures else 0


def main(argv=None):
    args = parse_args(argv)
    handlers = [logging.StreamHandler()]
    if args.log_file:
        try:
            handlers.append(logging.FileHandler(args.log_file, encoding="utf-8"))
        except OSError:
            LOG.error("Could not open log file: %s", args.log_file)
            return 2
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s", handlers=handlers
    )
    # Avoid verbose dependency logs that may contain configured request URLs.
    logging.getLogger("urllib3").setLevel(logging.WARNING)
    try:
        with requests.Session() as session:
            return run(args, session)
    finally:
        for handler in handlers:
            logging.getLogger().removeHandler(handler)
            handler.close()


if __name__ == "__main__":
    raise SystemExit(main())
