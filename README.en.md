# Cloudflare DDNS

[Português (Brasil)](README.md) | **English** | [Italiano](README.it.md) | [Français](README.fr.md) | [Deutsch](README.de.md) | [Español](README.es.md)

![Version](https://img.shields.io/badge/version-1.2.0-blue)
[![MIT License](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![Tests](https://github.com/rmbinformatica/cloudflare-ddns/actions/workflows/tests.yml/badge.svg)](https://github.com/rmbinformatica/cloudflare-ddns/actions/workflows/tests.yml)

A lightweight Dynamic DNS (DDNS) updater for Cloudflare, written in Python for system administrators, managed service providers (MSPs), on-premises servers and self-hosted environments.

Keep your DNS records synchronized with your internet connection's public IP address, even when your ISP changes it. A single script can update IPv4 and IPv6 records across multiple domains, DNS zones and Cloudflare accounts.

Developed by [Renato Monteiro Batista](https://github.com/renatomb) and maintained by [RMB Informática](https://rmbinformatica.com).

## Table of contents

- [Features](#features)
- [Requirements](#requirements)
- [Installation](#installation)
- [Cloudflare setup](#cloudflare-setup)
- [Configuration](#configuration)
- [Usage and command-line options](#usage-and-command-line-options)
- [Automatic scheduling](#automatic-scheduling)
- [Security and limitations](#security-and-limitations)
- [Troubleshooting](#troubleshooting)
- [Tests](#tests)
- [Contributing and license](#contributing-and-license)

## Features

- Support for A (IPv4) and AAAA (IPv6) DNS records.
- Multiple records, zones, domains and accounts in a single INI configuration file.
- Scoped API token authentication and backward compatibility with the Global API Key.
- Per-section credentials, supplied directly in the INI file or through environment variables.
- Automatic record ID lookup by name and type when omitted, with optional creation using `--create-record`.
- Checks the existing DNS record before updating it: no write is performed if the IP address has not changed.
- Partial updates using PATCH, sending only the new IP address and preserving other record properties.
- Public IP validation and verification of the record ID, name and type before writing.
- Fallback IP discovery services and per-IP-family caching during each execution.
- Configurable HTTP timeouts, error handling and continued processing of other sections if an operational error occurs.
- Dry-run mode, section selection, logging and exit codes.
- Runs on Linux, Windows and macOS without Docker or a continuously running service.

### How it works

1. The script reads the configuration file.
2. It discovers and validates the public address for the corresponding IP family.
3. It queries the DNS record through the Cloudflare API by ID or by name and type. If the record does not exist, it can create it when `--create-record` is enabled.
4. It compares the addresses. If they are identical, the record is left unchanged.
5. If they differ, it sends only the `content` field using PATCH and verifies the response.
6. It logs the result and processes the next section.

Each run exits after processing the selected sections. Use your operating system's scheduler for periodic updates.

## Requirements

- Python 3.10 or later (Python 3.10 and 3.13 are included in the project's test matrix).
- The Python `requests` library.
- HTTPS connectivity to the Cloudflare API and the public IP discovery services.
- A DNS zone managed by Cloudflare. A and AAAA records can be created by the script using `--create-record`.
- Authorized access to the Cloudflare API.

## Installation

Clone the repository:

~~~bash
git clone https://github.com/rmbinformatica/cloudflare-ddns.git
cd cloudflare-ddns
~~~

### Linux and macOS

A virtual environment is recommended:

~~~bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp config.example.ini config.ini
~~~

### Windows (PowerShell)

~~~powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item config.example.ini config.ini
~~~

The following examples assume that the virtual environment is active or that the appropriate Python interpreter is on your PATH. On Windows, if you prefer not to activate the virtual environment, replace `python` with `.\.venv\Scripts\python.exe`.

## Cloudflare setup

### 1. Create or identify the DNS record

1. Sign in to the [Cloudflare dashboard](https://dash.cloudflare.com/).
2. Select the account and domain you want to update.
3. Go to **DNS > Records**.
4. If the record does not exist, select **Add record** and configure:
   - **Type:** A for IPv4 or AAAA for IPv6.
   - **Name:** the desired subdomain (for example, `vpn`) or `@` for the root domain.
   - **IP address:** the current address of the service.
   - **Proxy status:** select the appropriate setting for your application. For direct VPN or SSH access, typically use **DNS only**.
   - **TTL:** choose a value appropriate for your needs.
5. Save the record.

You can skip manual record creation and use `--create-record` instead, as shown in the examples below. For dual-stack setups, configure one A record and one AAAA record, even if both use the same name. The script does not delete records.

### 2. Obtain the Zone ID

1. Open the domain you want to manage in the dashboard.
2. Go to **Overview**.
3. Locate the **Zone ID**, usually in the API information area, and copy its value.

Do not confuse the Zone ID with the Account ID. Every zone has its own identifier.

Reference: [Find account and zone IDs](https://developers.cloudflare.com/fundamentals/account/find-account-and-zone-ids/).

### 3. Create a scoped API token (recommended)

A scoped API token limits the permissions and zones a credential can access. Unlike the Global API Key, it does not require access to all of the user's resources.

1. Go to [My Profile > API Tokens](https://dash.cloudflare.com/profile/api-tokens).
2. Click **Create Token**.
3. Select the **Edit zone DNS** template or create a custom token.
4. Give it a descriptive name, such as Cloudflare DDNS - example.com.
5. Under **Permissions**, verify the following permission:

   | Category | Resource | Permission |
   | --- | --- | --- |
   | Zone | DNS | Edit |

   DNS Edit (called DNS Write in the API documentation) permits reading and modifying DNS records. The script does not require additional administrative permissions because the zone ID is supplied in the configuration.

6. Under **Zone Resources**, restrict access:

   | Rule | Scope | Domain |
   | --- | --- | --- |
   | Include | Specific zone | example.com |

   If you have multiple accounts, select the correct account and zone. Prefer separate tokens for different customers. Avoid granting access to all zones unless necessary.

7. If the machine has a dynamic public IP address, do not restrict the token to its current public IP under **Client IP Address Filtering**. An IP change could prevent the updater from authenticating. Use this restriction only when there is a suitable, stable outbound IP.
8. Optionally configure the token's validity period and plan to renew it before it expires.
9. Continue to the summary, review the permissions and scope, and confirm with **Create Token**.
10. Copy the token secret and store it securely. Cloudflare will not display the original secret again after this step.

> [!IMPORTANT]
> DNS Edit applies to DNS records throughout the authorized zone, not just the host configured in this script. Use the narrowest possible scope and never publish the token in a repository.

Official reference: [Create API token](https://developers.cloudflare.com/fundamentals/api/get-started/create-token/).

### 4. Obtain the Record ID

The Record ID identifies a specific DNS record within a zone. A and AAAA records have different IDs, even if they share the same name.

This field is optional: leave `record_id` empty and the updater will locate a record by name and type. If multiple records share the same name and type, provide the exact ID. To look it up manually, use the interactive utility below, which prompts for the token without displaying it.

Run `get-record-id.py`:

~~~bash
python get-record-id.py
~~~

Enter the requested information: Zone ID, fully qualified DNS name, record type (A or AAAA), and API token. The utility currently displays its prompts and results in Portuguese. Example output (fictional values):

~~~text
Record ID: 00000000000000000000000000000001
Tipo: A | Nome: vpn.example.com | IP: 192.0.2.10
~~~

Copy the displayed Record ID into the INI file if desired. If multiple records are returned, identify the correct one by checking its current IP address. If no records are returned, check the full DNS name, type, zone and whether the record exists.

Official reference: [List DNS Records](https://developers.cloudflare.com/api/resources/dns/subresources/records/methods/list/).

## Configuration

Copy [config.example.ini](config.example.ini) to `config.ini` and edit the values for your installation. Save the file using UTF-8 encoding.

Each INI section represents one DNS record. IDs in the examples are fictional; replace them with actual 32-character hexadecimal identifiers.

### Configuration fields

| Field | Description |
| --- | --- |
| `zone_id` | Cloudflare zone identifier. Required. |
| `record_id` | DNS record identifier. Optional; omit or leave empty to look up the record by name and type. |
| `host_record` | Fully qualified DNS name, e.g. vpn.example.com. Required. |
| `record_type` | A or AAAA. Optional if the section name ends in ipv4 or ipv6. |
| `api_token` | API token supplied directly in the INI file. |
| `api_token_env` | Name of the environment variable containing the API token. |
| `x_auth_email` | Account email address (legacy authentication). |
| `x_auth_key` | Global API Key (legacy authentication). |
| `x_auth_email_env` | Name of the environment variable containing the account email address. |
| `x_auth_key_env` | Name of the environment variable containing the Global API Key. |

**Choose one way to supply your token:** use `api_token = YOUR_API_TOKEN` to paste the actual token into your local INI file, or `api_token_env = CLOUDFLARE_API_TOKEN` to specify the name of an environment variable that you have already set. Comment out or remove the other option; do not use both at the same time. The same rule applies to each pair of legacy credential fields. An API token takes precedence over legacy credentials; remove the old fields after migrating.

If `record_type` is omitted, the IP family is inferred from the ipv4 or ipv6 suffix of the section name. An explicit `record_type` takes precedence.

### Example 1 — IPv4 with an API token in the INI file

~~~ini
[vpn_ipv4]
zone_id = 00000000000000000000000000000001
record_id = 00000000000000000000000000000002
host_record = vpn.example.com
api_token = YOUR_API_TOKEN
~~~

This is the simplest option for a local configuration file with restricted access. Never put a real token in the public example file.

### Example 2 — IPv6 with an environment variable

~~~ini
[server_ipv6]
zone_id = 00000000000000000000000000000001
record_id = 00000000000000000000000000000003
host_record = server.example.com
api_token_env = CLOUDFLARE_API_TOKEN
~~~

In the INI file, specify the variable name, not its value. Before running the script, make the variable available in the process environment.

**Linux and macOS (Bash):**

~~~bash
read -r -s -p "API Token: " CLOUDFLARE_API_TOKEN
echo
export CLOUDFLARE_API_TOKEN
python cloudflare_ddns.py --dry-run
~~~

**Windows (PowerShell):**

~~~powershell
$secret = Read-Host "API Token" -AsSecureString
$env:CLOUDFLARE_API_TOKEN = [System.Net.NetworkCredential]::new("", $secret).Password
python cloudflare_ddns.py --dry-run
~~~

These variables are defined in the current session and inherited by processes launched from it. For a scheduled task, configure them in the task's own environment or use a protected INI file. The script does not automatically load `.env` files.

To remove the variable when finished, use `unset CLOUDFLARE_API_TOKEN` in Bash or `Remove-Item Env:CLOUDFLARE_API_TOKEN` in PowerShell.

### Example 3 — Dual-stack (IPv4 and IPv6)

~~~ini
[server_ipv4]
zone_id = 00000000000000000000000000000001
record_id = 00000000000000000000000000000002
host_record = server.example.com
api_token_env = CLOUDFLARE_API_TOKEN

[server_ipv6]
zone_id = 00000000000000000000000000000001
record_id = 00000000000000000000000000000003
host_record = server.example.com
api_token_env = CLOUDFLARE_API_TOKEN
~~~

Each record has its own Record ID. The token can be shared by records within the same authorized zone.

### Example 4 — Multiple domains and accounts

~~~ini
[customer-a]
record_type = A
zone_id = 00000000000000000000000000000001
record_id = 00000000000000000000000000000002
host_record = vpn.example.com
api_token_env = TOKEN_CUSTOMER_A

[customer-b]
record_type = A
zone_id = 00000000000000000000000000000004
record_id = 00000000000000000000000000000005
host_record = access.example.net
api_token_env = TOKEN_CUSTOMER_B
~~~

Each section has independent credentials and can target a different account or zone. Section names can be chosen freely when `record_type` is specified.

**Note:** All records of the same IP family receive the public address discovered from the machine running the script. To update physical sites with different public connections, run the script at each site with its corresponding configuration.

### Example 5 — Global API Key backward compatibility

~~~ini
[ipv4]
zone_id = 00000000000000000000000000000001
record_id = 00000000000000000000000000000002
host_record = vpn.example.com
x_auth_email = user@example.com
x_auth_key = YOUR_GLOBAL_API_KEY
~~~

Legacy authentication is still supported. The script logs a warning recommending a scoped API token instead.

### Example 6 — Automatically find or create a DNS record

~~~ini
[new_ipv4]
zone_id = 00000000000000000000000000000001
record_id =
host_record = new.example.com
api_token = YOUR_API_TOKEN
~~~

With an empty `record_id`, the script searches the specified zone for the exact DNS name and type. If exactly one record matches, it updates it normally. If multiple records match, it requires an explicit Record ID to avoid modifying the wrong record.

To preview record creation:

~~~bash
python cloudflare_ddns.py -s new_ipv4 --create-record --dry-run
~~~

To create the record if it does not exist (or update it if it does):

~~~bash
python cloudflare_ddns.py -s new_ipv4 --create-record
~~~

New records use the discovered public IP address, automatic TTL and **DNS only** (proxy disabled). Adjust the proxy and TTL settings in the dashboard afterward if necessary; subsequent updates preserve these properties. The script logs the ID of the record it finds or creates and does not modify the INI file. You can leave the ID empty to look up the record on every run.

If an explicitly configured ID no longer exists, `--create-record` allows the script to search again by name and type after a record-not-found response. Correct the ID in the INI or leave it empty for subsequent runs. Authentication, permission and network errors are not treated as missing records. No records are created without this flag.

### Migrating from the original script

If you previously used `atualiza-ip-cloudflare.py` from the [original repository](https://github.com/renatomb/scripts_python):

1. Install the current version following the instructions in this README.
2. Copy your existing `cfg_atualiza-ip.ini` to `config.ini`, or select it with `--config`.
3. Run the script with `--dry-run` first.
4. Review the results and, if correct, update your scheduled task's command.
5. Replace the Global API Key with a scoped API token whenever possible.

There is no need to change existing section names or fields when migrating a valid legacy configuration.

## Usage and command-line options

By default, `config.ini` is read from the current working directory, which is not necessarily the directory containing the script.

First, test your configuration without changing DNS:

~~~bash
python cloudflare_ddns.py --dry-run -v
~~~

Run normally when ready:

~~~bash
python cloudflare_ddns.py
~~~

### Available options

| Option | Description |
| --- | --- |
| `-h, --help` | Display command-line help. |
| `--version` | Display the script version. |
| `-c, --config FILE` | Select the INI file. Default: config.ini. |
| `-s, --section SECTION` | Process only the specified section. Repeat to select multiple sections. |
| `--timeout SECONDS` | Positive connection/read timeout per HTTP request. Default: 10 seconds. |
| `--dry-run` | Query the discovery services and API without modifying DNS. |
| `--create-record` | Create a missing record after a lookup by name and type. Can be combined with --dry-run. |
| `--log-file FILE` | Append logs to a file in addition to standard error (stderr). |
| `-v, --verbose` | Enable detailed diagnostic messages. |

### Examples

Display the version and help:

~~~bash
python cloudflare_ddns.py --version
python cloudflare_ddns.py --help
~~~

Use a different configuration file:

~~~bash
python cloudflare_ddns.py --config customer01.ini
~~~

Select a single record:

~~~bash
python cloudflare_ddns.py --section server_ipv4
~~~

Select two sections:

~~~bash
python cloudflare_ddns.py -s server_ipv4 -s server_ipv6
~~~

Preview an update with a longer timeout:

~~~bash
python cloudflare_ddns.py -c config.ini --timeout 20 --dry-run -v
~~~

Save logs to a file:

~~~bash
python cloudflare_ddns.py --log-file ddns.log
~~~

Combine options:

~~~bash
python cloudflare_ddns.py -c customer01.ini -s vpn_ipv4 --timeout 15 --log-file customer01.log
~~~

Dry-run mode requires network connectivity and valid credentials. It reports what would be updated or, with `--create-record`, created, but does not test actual write permissions or send PATCH or POST requests.

### Logs

Illustrative examples:

~~~text
2026-11-28 12:00:00 INFO [vpn_ipv4] vpn.example.com unchanged (198.51.100.10)
2026-11-28 12:05:00 INFO [vpn_ipv4] vpn.example.com updated: 198.51.100.10 -> 198.51.100.20
2026-11-28 12:05:00 INFO Completed: 1 successful, 0 failed
~~~

The main updater emits messages in English. Operational logs do not include the API token, Global API Key or raw HTTP response bodies. They may, however, contain hostnames and IP addresses.

### Exit codes

| Code | Meaning |
| --- | --- |
| 0 | All selected sections were processed successfully, including unchanged records or successful dry runs. |
| 1 | At least one section encountered an operational error. Other sections are still processed. |
| 2 | Global configuration or initialization error, inaccessible log file, or invalid arguments. |

In Bash, check the exit code immediately after running the script with `echo $?`. In PowerShell, use `$LASTEXITCODE`.

## Automatic scheduling

Cloudflare DDNS performs one update cycle per invocation. Use cron or Windows Task Scheduler to run it periodically.

### Linux (cron)

Assuming an installation in `/opt/cloudflare-ddns`, a virtual environment in `.venv` and a protected local INI file:

~~~bash
crontab -e
~~~

Example: run every five minutes.

~~~cron
*/5 * * * * /opt/cloudflare-ddns/.venv/bin/python /opt/cloudflare-ddns/cloudflare_ddns.py --config /opt/cloudflare-ddns/config.ini --log-file /opt/cloudflare-ddns/ddns.log
~~~

Adjust the paths and use a non-administrative account with read access to the configuration and write access to the log file. If you use environment variables, make them securely available to the process launched by cron; it does not automatically inherit your interactive session.

Use our [Online Crontab Generator](https://rmbinformatica.com.br/crontab/) to create other schedules.

### Windows (Task Scheduler)

1. Open **Task Scheduler** (taskschd.msc).
2. Select **Create Task** and enter a name, such as Cloudflare DDNS.
3. On the **Triggers** tab, create a daily trigger that repeats every five minutes indefinitely.
4. On the **Actions** tab, add a **Start a program** action.
5. Configure the following fields, adjusting the paths as needed:

   | Field | Example |
   | --- | --- |
   | Program/script | C:\cloudflare-ddns\.venv\Scripts\python.exe |
   | Add arguments | "C:\cloudflare-ddns\cloudflare_ddns.py" --config "C:\cloudflare-ddns\config.ini" --log-file "C:\cloudflare-ddns\ddns.log" |
   | Start in | C:\cloudflare-ddns |

6. Configure the task not to start a new instance if the previous instance is still running.
7. Use an account with the required file permissions, without requesting administrative elevation.
8. Save the task, run it manually from Task Scheduler and verify the result and logs.

If you use `api_token_env`, make sure the task's account and environment have access to the variable. A token set in an interactive PowerShell session is not automatically available to the scheduled task.

### macOS

You can use launchd or cron. Specify absolute paths to the Python interpreter, script, INI file and log file, following the same principles as the previous examples.

## Security and limitations

- Prefer API tokens restricted to the required zone and avoid the Global API Key in new installations.
- Never publish credentials, including those stored in custom INI files. The `.gitignore` excludes `config.ini`, `cfg_atualiza-ip.ini` and `.env`, but does not automatically exclude every INI file with another name or files already tracked by Git.
- On Linux/macOS, restrict the configuration file with `chmod 600 config.ini`. On Windows, restrict NTFS permissions to the account running the script and authorized administrators.
- If a credential is exposed, revoke it immediately and create a replacement. Deleting a file or commit does not invalidate a secret.
- The script discovers the public IP through external services: ipify, ipinfo.io and SeeIP, depending on the IP family. These services receive the request's source IP address but do not receive Cloudflare credentials.
- Discovery uses the process's outbound network route. VPNs, proxies, multiple connections or CGNAT may result in an address different from the one expected.
- DDNS does not provide a dedicated public IP, bypass CGNAT, open ports, change firewall rules or establish IPv6 connectivity.
- The discovered IPv6 address is the public address used by the machine when connecting to the external service. Verify that it is the address intended to receive incoming connections, especially if temporary privacy addresses are enabled.
- For proxied records, public DNS queries may return Cloudflare IPs rather than the origin IP. The script queries the API, not just public DNS resolution.
- The script does not perform ISP failover on its own or select an outbound interface per section.
- Log files are append-only; configure external log rotation for regular execution.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| Could not read configuration file | Check the INI path, UTF-8 encoding and read permissions. |
| Missing configuration option | Check the required fields in the section. |
| Environment variable ... is missing or empty | Define the variable in the environment of the process running the script. |
| HTTP status 401 or 403 | Check the credentials, expiration, zone scope, DNS permissions and any source IP restrictions. |
| HTTP status 404 | Check the zone and record identifiers. |
| DNS record not found | Check the name and type, or use --create-record to create the record. |
| Multiple matching DNS records | Run get-record-id.py and provide the exact Record ID in the INI file. |
| Acesso negado (access denied in get-record-id.py) | Check token validity, scope and DNS Read/Edit permissions; the utility reports the HTTP status and any Cloudflare error codes. |
| HTTP status 429 | Reduce the execution frequency and check the API rate limits. |
| Could not discover a valid public IPv4/IPv6 address | Check connectivity for the relevant IP family, firewall rules and access to external services. |
| Cloudflare record ... does not match configuration | Check the ID, fully qualified DNS name and record type. |
| unchanged | The stored address already matches the public IP. This is not an error. |
| would change | Dry-run mode detected a change without modifying the record. |

For diagnosis, run:

~~~bash
python cloudflare_ddns.py --dry-run --verbose
~~~

## Tests

The unit tests use Python's standard-library `unittest` module and mock HTTP requests. They do not require real tokens or modify DNS records.

From the repository root, with the dependencies installed:

~~~bash
python -m unittest discover -s tests -v
~~~

The [GitHub Actions](https://github.com/rmbinformatica/cloudflare-ddns/actions) workflow is configured to run the test suite on Linux, Windows and macOS.

## Contributing and license

Suggestions, fixes and contributions are welcome. Open an [issue](https://github.com/rmbinformatica/cloudflare-ddns/issues) or submit a pull request. When reporting issues, remove credentials, addresses and other sensitive information from your examples.

This project is released under the [MIT License](LICENSE).

**Author:** [Renato Monteiro Batista](https://github.com/renatomb)  
**Maintainer:** [RMB Informática](https://rmbinformatica.com)  
**Official repository:** [rmbinformatica/cloudflare-ddns](https://github.com/rmbinformatica/cloudflare-ddns)

This is an independent project and is not officially affiliated with Cloudflare.
