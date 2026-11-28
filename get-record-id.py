#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Cloudflare DDNS - DNS record ID lookup
# Author: Renato Monteiro Batista
# Maintained by RMB Informática
# Repository: https://github.com/rmbinformatica/cloudflare-ddns
# SPDX-License-Identifier: MIT

import re
import sys
from getpass import getpass

import requests

from cloudflare_ddns import DDNSError, CloudflareHTTPError, dns_name, list_records


def main():
    try:
        zone_id = input("Zone ID: ").strip()
        if not re.fullmatch(r"[0-9a-fA-F]{32}", zone_id):
            raise DDNSError("Zone ID inválido: informe 32 caracteres hexadecimais.")
        host = dns_name(input("Nome DNS completo: ").strip())
        kind = input("Tipo (A ou AAAA): ").strip().upper()
        if kind not in ("A", "AAAA"):
            raise DDNSError("Tipo inválido: informe A ou AAAA.")
        token = getpass("API Token: ").strip()
        if not token or "\r" in token or "\n" in token:
            raise DDNSError("API Token ausente ou inválido.")

        with requests.Session() as session:
            records = list_records(session, zone_id, host, kind,
                                   {"Authorization": f"Bearer {token}"}, 10)
        if not records:
            print("Nenhum registro encontrado. Confira a zona, o nome e o tipo.")
            return 1
        for record in records:
            print(f"Record ID: {record['id']}")
            print(f"Tipo: {record['type']} | Nome: {record['name']} | IP: {record.get('content', '')}")
        if len(records) > 1:
            print("Há vários registros. Identifique o correto pelo endereço IP.")
        return 0
    except CloudflareHTTPError as exc:
        messages = {
            401: "Falha de autenticação. Confira se o token é válido e não expirou.",
            403: "Acesso negado. Confira o token, as permissões DNS Read/Edit, "
                 "a zona autorizada e as restrições de IP ou validade.",
            404: "Zona ou recurso não encontrado. Confira o Zone ID.",
            429: "Limite de requisições atingido. Tente novamente mais tarde.",
        }
        print(f"Erro HTTP {exc.status}: {messages.get(exc.status, 'Falha na consulta à Cloudflare.')}",
              file=sys.stderr)
        if exc.codes:
            print("Códigos Cloudflare: " + ", ".join(map(str, exc.codes)), file=sys.stderr)
        return 1
    except DDNSError as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 1
    except (EOFError, KeyboardInterrupt):
        print("\nConsulta cancelada.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
