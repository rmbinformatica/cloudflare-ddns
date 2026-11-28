import configparser
import ipaddress
import importlib.util
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import requests

import cloudflare_ddns as ddns

ZONE = "a" * 32
RECORD = "b" * 32
HOST = "host.example.com"
PUBLIC4 = "1.1.1.1"
PUBLIC6 = "2606:4700:4700::1111"


def response(payload, status=200):
    result = Mock()
    result.status_code = status
    result.json.return_value = payload
    return result


def cf(content=PUBLIC4, kind="A", name=HOST, record_id=RECORD):
    return response({"success": True, "result": {
        "id": record_id, "type": kind, "name": name, "content": content,
        "ttl": 300, "proxied": True,
    }})


def section(**overrides):
    config = configparser.ConfigParser(interpolation=None)
    config["host_ipv4"] = dict(zone_id=ZONE, record_id=RECORD,
                               host_record=HOST, api_token="dummy-token", **overrides)
    return config["host_ipv4"]


class TestDDNS(unittest.TestCase):
    def setUp(self):
        self.session = Mock(spec=requests.Session)

    def test_token_auth(self):
        self.assertEqual(ddns.auth_headers(section()),
                         {"Authorization": "Bearer dummy-token"})

    def test_environment_token(self):
        cfg = section()
        del cfg["api_token"]
        cfg["api_token_env"] = "TEST_DDNS_TOKEN"
        with patch.dict(os.environ, {"TEST_DDNS_TOKEN": "env-token"}):
            self.assertEqual(ddns.auth_headers(cfg),
                             {"Authorization": "Bearer env-token"})

    def test_missing_env_token(self):
        cfg = section()
        del cfg["api_token"]
        cfg["api_token_env"] = "DDNS_TEST_MISSING"
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(ddns.DDNSError):
                ddns.auth_headers(cfg)

    def test_conflicting_token_options(self):
        cfg = section(api_token_env="TEST_TOKEN")
        with self.assertRaises(ddns.DDNSError):
            ddns.auth_headers(cfg)

    def test_legacy_auth(self):
        cfg = section(x_auth_email="admin@example.com", x_auth_key="dummy-key")
        del cfg["api_token"]
        self.assertEqual(ddns.auth_headers(cfg), {
            "X-Auth-Email": "admin@example.com", "X-Auth-Key": "dummy-key"})

    def test_record_types(self):
        self.assertEqual(ddns.record_type("host_ipv6", section()), "AAAA")
        self.assertEqual(ddns.record_type("anything", section(record_type="a")), "A")
        with self.assertRaises(ddns.DDNSError):
            ddns.record_type("anything", section())

    def test_public_addresses(self):
        self.assertEqual(str(ddns.validated_ip(PUBLIC4, 4, public=True)), PUBLIC4)
        self.assertEqual(str(ddns.validated_ip(PUBLIC6, 6, public=True)), PUBLIC6)
        for value in ("192.168.1.1", "100.64.0.1", "224.0.0.1",
                      "not-an-ip", PUBLIC6, None):
            with self.subTest(value=value), self.assertRaises(ddns.DDNSError):
                ddns.validated_ip(value, 4, public=True)

    def test_discovery_fallback_and_timeout(self):
        self.session.request.side_effect = [
            requests.Timeout(), response({"ip": PUBLIC4})]
        self.assertEqual(str(ddns.discover_ip(self.session, 4, 3)), PUBLIC4)
        self.assertEqual(self.session.request.call_count, 2)
        self.assertEqual(self.session.request.call_args.kwargs["timeout"], 3)

    def test_discovery_rejects_wrong_family(self):
        self.session.request.return_value = response({"ip": PUBLIC4})
        with self.assertRaises(ddns.DDNSError):
            ddns.discover_ip(self.session, 6, 1)

    def test_unchanged_and_cache(self):
        self.session.request.side_effect = [
            response({"ip": PUBLIC4}), cf(), cf()]
        cache = {}
        for _ in range(2):
            self.assertEqual(ddns.update_record(self.session, "host_ipv4",
                                                section(), cache, 2), "unchanged")
        self.assertEqual(self.session.request.call_count, 3)
        self.assertTrue(all(call.args[0] == "GET"
                            for call in self.session.request.call_args_list))

    def test_patch_changes_only_content(self):
        self.session.request.side_effect = [
            response({"ip": PUBLIC4}), cf("8.8.8.8"), cf()]
        self.assertEqual(ddns.update_record(self.session, "host_ipv4",
                                            section(), {}, 2), "updated")
        call = self.session.request.call_args
        self.assertEqual(call.args[0], "PATCH")
        self.assertEqual(call.kwargs["json"], {"content": PUBLIC4})
        self.assertFalse(call.kwargs["allow_redirects"])

    def test_dry_run(self):
        self.session.request.side_effect = [
            response({"ip": PUBLIC4}), cf("8.8.8.8")]
        self.assertEqual(ddns.update_record(self.session, "host_ipv4",
                                            section(), {}, 2, True), "dry-run")
        self.assertEqual(self.session.request.call_count, 2)

    def test_ipv6_equivalent_addresses_are_unchanged(self):
        self.session.request.side_effect = [
            response({"ip": PUBLIC6}),
            cf("2606:4700:4700:0:0:0:0:1111", "AAAA")]
        self.assertEqual(ddns.update_record(self.session, "host_ipv6",
                                            section(), {}, 2), "unchanged")

    def test_record_mismatch_prevents_write(self):
        for current in (cf(name="wrong.example.com"), cf(kind="AAAA"),
                        cf(record_id="c" * 32)):
            with self.subTest(current=current):
                self.session.reset_mock()
                self.session.request.side_effect = [response({"ip": PUBLIC4}), current]
                with self.assertRaises(ddns.DDNSError):
                    ddns.update_record(self.session, "host_ipv4", section(), {}, 2)
                self.assertEqual(self.session.request.call_count, 2)

    def test_api_failure_does_not_expose_body(self):
        self.session.request.return_value = response({
            "success": False, "errors": [{"code": 10000, "message": "SECRET"}]})
        with self.assertRaises(ddns.DDNSError) as context:
            ddns.cloudflare_request(self.session, "GET", "https://example.com",
                                    {}, 1)
        self.assertIn("10000", str(context.exception))
        self.assertNotIn("SECRET", str(context.exception))

    def test_http_error(self):
        self.session.request.return_value = response({}, 403)
        with self.assertRaisesRegex(ddns.DDNSError, "403"):
            ddns.http_json(self.session, "GET", "https://example.com", 1)

    def test_invalid_json(self):
        self.session.request.return_value = response({})
        self.session.request.return_value.json.side_effect = ValueError()
        with self.assertRaisesRegex(ddns.DDNSError, "JSON"):
            ddns.http_json(self.session, "GET", "https://example.com", 1)

    def test_patch_confirmation(self):
        self.session.request.side_effect = [
            response({"ip": PUBLIC4}), cf("8.8.8.8"), cf("8.8.8.8")]
        with self.assertRaises(ddns.DDNSError):
            ddns.update_record(self.session, "host_ipv4", section(), {}, 2)

    def test_section_failure_isolated_and_exit_code(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.ini"
            path.write_text("[bad_ipv4]\n[good_ipv4]\n", encoding="utf-8")
            args = ddns.parse_args(["--config", str(path)])
            with patch.object(ddns, "update_record",
                              side_effect=[ddns.DDNSError("failure"), "updated"]) as update:
                self.assertEqual(ddns.run(args, self.session), 1)
                self.assertEqual(update.call_count, 2)
            with patch.object(ddns, "update_record", return_value="unchanged") as update:
                args = ddns.parse_args(["-c", str(path), "-s", "good_ipv4"])
                self.assertEqual(ddns.run(args, self.session), 0)
                self.assertEqual(update.call_count, 1)
            args = ddns.parse_args(["-c", str(path), "-s", "unknown"])
            self.assertEqual(ddns.run(args, self.session), 2)

    def test_lookup_without_id(self):
        cfg = section()
        del cfg["record_id"]
        self.session.request.side_effect = [
            response({"ip": PUBLIC4}),
            response({"success": True, "result": [cf().json()["result"]]})]
        self.assertEqual(ddns.update_record(self.session, "host_ipv4", cfg, {}, 2),
                         "unchanged")

    def test_create_requires_flag(self):
        cfg = section()
        cfg["record_id"] = ""
        self.session.request.side_effect = [
            response({"ip": PUBLIC4}), response({"success": True, "result": []})]
        with self.assertRaisesRegex(ddns.DDNSError, "--create-record"):
            ddns.update_record(self.session, "host_ipv4", cfg, {}, 2)
        self.assertEqual(self.session.request.call_count, 2)

    def test_create_record(self):
        cfg = section()
        cfg["record_id"] = ""
        self.session.request.side_effect = [
            response({"ip": PUBLIC4}), response({"success": True, "result": []}), cf()]
        self.assertEqual(ddns.update_record(self.session, "host_ipv4", cfg, {}, 2,
                                            create_record=True), "created")
        call = self.session.request.call_args
        self.assertEqual(call.args[0], "POST")
        self.assertEqual(call.kwargs["json"], {"name": HOST, "type": "A",
                         "content": PUBLIC4, "ttl": 1, "proxied": False})

    def test_dry_run_creation(self):
        cfg = section()
        cfg["record_id"] = ""
        self.session.request.side_effect = [
            response({"ip": PUBLIC4}), response({"success": True, "result": []})]
        self.assertEqual(ddns.update_record(self.session, "host_ipv4", cfg, {}, 2,
                                            True, True), "dry-run")
        self.assertEqual(self.session.request.call_count, 2)

    def test_create_ambiguous_record(self):
        cfg = section()
        cfg["record_id"] = ""
        record = cf().json()["result"]
        self.session.request.side_effect = [
            response({"ip": PUBLIC4}),
            response({"success": True, "result": [record, dict(record, id="c"*32)]})]
        with self.assertRaisesRegex(ddns.DDNSError, "Multiple"):
            ddns.update_record(self.session, "host_ipv4", cfg, {}, 2, create_record=True)
        self.assertEqual(self.session.request.call_count, 2)

    def test_missing_explicit_id_fallback(self):
        self.session.request.side_effect = [
            response({"ip": PUBLIC4}), response({"errors": [{"code": 81044}]}, 404),
            response({"success": True, "result": []}), cf()]
        self.assertEqual(ddns.update_record(self.session, "host_ipv4", section(), {}, 2,
                                            create_record=True), "created")

    def test_auth_error_never_creates(self):
        for status in (401, 403, 429, 500):
            with self.subTest(status=status):
                self.session.reset_mock()
                self.session.request.side_effect = [
                    response({"ip": PUBLIC4}), response({"errors": [{"code": 10000}]}, status)]
                with self.assertRaises(ddns.CloudflareHTTPError):
                    ddns.update_record(self.session, "host_ipv4", section(), {}, 2,
                                       create_record=True)
                self.assertEqual(self.session.request.call_count, 2)

    def test_lookup_failure_never_creates(self):
        cfg = section()
        cfg["record_id"] = ""
        self.session.request.side_effect = [
            response({"ip": PUBLIC4}), response({"success": False, "result": []})]
        with self.assertRaises(ddns.DDNSError):
            ddns.update_record(self.session, "host_ipv4", cfg, {}, 2, create_record=True)
        self.assertEqual(self.session.request.call_count, 2)

    def test_lookup_pagination(self):
        record = cf().json()["result"]
        self.session.request.side_effect = [
            response({"success": True, "result": [record], "result_info": {"total_pages": 2}}),
            response({"success": True, "result": [dict(record, id="c"*32)],
                      "result_info": {"total_pages": 2}})]
        self.assertEqual(len(ddns.list_records(self.session, ZONE, HOST, "A", {}, 2)), 2)
        self.assertEqual(self.session.request.call_args.kwargs["params"]["page"], 2)

    def test_lookup_helper_forbidden(self):
        spec = importlib.util.spec_from_file_location(
            "get_record_id", Path(ddns.__file__).with_name("get-record-id.py"))
        helper = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(helper)
        with patch("builtins.input", side_effect=[ZONE, HOST, "A"]), \
             patch.object(helper, "getpass", return_value="secret-token"), \
             patch.object(helper, "list_records",
                          side_effect=ddns.CloudflareHTTPError(403, [10000])), \
             patch("sys.stderr") as stderr:
            self.assertEqual(helper.main(), 1)
            output = "".join(call.args[0] for call in stderr.write.call_args_list)
            self.assertIn("Acesso negado", output)
            self.assertIn("10000", output)
            self.assertNotIn("secret-token", output)

    def test_invalid_timeout(self):
        for value in ("0", "-1", "nan", "inf", "bad"):
            with self.subTest(value=value), self.assertRaises(Exception):
                ddns.positive_timeout(value)

    def test_missing_configuration(self):
        with tempfile.TemporaryDirectory() as directory:
            args = ddns.parse_args(["-c", str(Path(directory) / "missing.ini")])
            self.assertEqual(ddns.run(args, self.session), 2)


if __name__ == "__main__":
    unittest.main()
