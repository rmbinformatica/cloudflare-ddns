# Cloudflare DDNS

[Português (Brasil)](README.md) | [English](README.en.md) | [Italiano](README.it.md) | [Français](README.fr.md) | **Deutsch** | [Español](README.es.md)

![Version](https://img.shields.io/badge/version-1.2.0-blue)
[![MIT-Lizenz](https://img.shields.io/badge/lizenz-MIT-green)](LICENSE)
[![Tests](https://github.com/rmbinformatica/cloudflare-ddns/actions/workflows/tests.yml/badge.svg)](https://github.com/rmbinformatica/cloudflare-ddns/actions/workflows/tests.yml)

Ein schlankes Werkzeug zur Aktualisierung dynamischer DNS-Einträge (DDNS) bei Cloudflare, entwickelt in Python für Systemadministratoren, Managed Service Provider (MSPs), lokale Server und selbst gehostete Umgebungen.

Halten Sie Ihre DNS-Einträge mit der öffentlichen IP-Adresse Ihres Internetanschlusses synchron, auch wenn Ihr Internetanbieter diese ändert. Ein einziges Skript kann IPv4- und IPv6-Einträge für verschiedene Domains, DNS-Zonen und Cloudflare-Konten aktualisieren.

Entwickelt von [Renato Monteiro Batista](https://github.com/renatomb) und gepflegt von [RMB Informática](https://rmbinformatica.com).

## Inhaltsverzeichnis

- [Funktionen](#funktionen)
- [Voraussetzungen](#voraussetzungen)
- [Installation](#installation)
- [Einrichtung bei Cloudflare](#einrichtung-bei-cloudflare)
- [Konfiguration](#konfiguration)
- [Verwendung und Kommandozeilenoptionen](#verwendung-und-kommandozeilenoptionen)
- [Automatische Ausführung](#automatische-ausführung)
- [Sicherheit und Einschränkungen](#sicherheit-und-einschränkungen)
- [Fehlerbehebung](#fehlerbehebung)
- [Tests](#tests)
- [Mitwirkung und Lizenz](#mitwirkung-und-lizenz)

## Funktionen

- Unterstützung für DNS-Einträge vom Typ A (IPv4) und AAAA (IPv6).
- Mehrere Einträge, Zonen, Domains und Konten in einer einzigen INI-Konfigurationsdatei.
- Authentifizierung mit API-Token mit eingeschränktem Geltungsbereich (Scoped API Token) und Abwärtskompatibilität mit dem Global API Key.
- Zugangsdaten pro Abschnitt, direkt in der INI-Datei oder über Umgebungsvariablen.
- Automatische Suche nach der Record ID anhand von Name und Typ, wenn sie nicht angegeben ist; optionales Anlegen von Einträgen mit `--create-record`.
- Prüfung des vorhandenen DNS-Eintrags vor der Aktualisierung: Hat sich die IP-Adresse nicht geändert, erfolgt kein Schreibzugriff.
- Teilaktualisierung per PATCH: Nur die neue IP-Adresse wird übertragen, die übrigen Eigenschaften bleiben erhalten.
- Validierung der öffentlichen IP-Adresse sowie Überprüfung von ID, Name und Typ des Eintrags vor dem Schreibzugriff.
- Alternative Dienste zur IP-Ermittlung und Zwischenspeicherung pro IP-Adressfamilie während eines Durchlaufs.
- Konfigurierbare HTTP-Timeouts, Fehlerbehandlung und weitere Verarbeitung der übrigen Abschnitte bei einem Betriebsfehler.
- Simulationsmodus (Dry Run), Auswahl einzelner Abschnitte, Protokollierung und Exit-Codes.
- Ausführung unter Linux, Windows und macOS ohne Docker oder dauerhaft laufenden Dienst.

### Funktionsweise

1. Das Skript liest die Konfigurationsdatei ein.
2. Es ermittelt und validiert die öffentliche Adresse der jeweiligen IP-Adressfamilie.
3. Es fragt den DNS-Eintrag über die Cloudflare-API anhand der ID oder anhand von Name und Typ ab. Falls der Eintrag fehlt, kann er mit `--create-record` angelegt werden.
4. Es vergleicht die Adressen. Stimmen sie überein, bleibt der Eintrag unverändert.
5. Andernfalls überträgt es ausschließlich das Feld `content` per PATCH und prüft die Antwort.
6. Es protokolliert das Ergebnis und verarbeitet den nächsten Abschnitt.

Jeder Durchlauf endet nach der Verarbeitung der ausgewählten Abschnitte. Verwenden Sie für regelmäßige Aktualisierungen die Aufgabenplanung Ihres Betriebssystems.

## Voraussetzungen

- Python 3.10 oder neuer (Python 3.10 und 3.13 sind in der Testmatrix des Projekts enthalten).
- Die Python-Bibliothek `requests`.
- HTTPS-Verbindung zur Cloudflare-API und zu den Diensten zur Ermittlung der öffentlichen IP-Adresse.
- Eine von Cloudflare verwaltete DNS-Zone. A- und AAAA-Einträge können mit `--create-record` durch das Skript angelegt werden.
- Autorisierter Zugriff auf die Cloudflare-API.

## Installation

Klonen Sie das Repository:

~~~bash
git clone https://github.com/rmbinformatica/cloudflare-ddns.git
cd cloudflare-ddns
~~~

### Linux und macOS

Die Verwendung einer virtuellen Python-Umgebung wird empfohlen:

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

Die folgenden Beispiele setzen voraus, dass die virtuelle Umgebung aktiviert ist oder der passende Python-Interpreter im PATH liegt. Wenn Sie die virtuelle Umgebung unter Windows nicht aktivieren möchten, ersetzen Sie `python` durch `.\.venv\Scripts\python.exe`.

## Einrichtung bei Cloudflare

### 1. DNS-Eintrag anlegen oder ermitteln

1. Melden Sie sich im [Cloudflare-Dashboard](https://dash.cloudflare.com/) an.
2. Wählen Sie das Konto und die Domain aus, die Sie aktualisieren möchten.
3. Wechseln Sie zu **DNS > Records** (DNS-Einträge).
4. Falls der Eintrag noch nicht existiert, wählen Sie **Add record** und konfigurieren Sie die folgenden Felder:
   - **Type:** A für IPv4 oder AAAA für IPv6.
   - **Name:** gewünschte Subdomain (beispielsweise `vpn`) oder `@` für die Hauptdomain.
   - **IP address:** aktuelle IP-Adresse des Dienstes.
   - **Proxy status:** passende Einstellung für Ihre Anwendung. Für direkten Zugriff per VPN oder SSH verwenden Sie in der Regel **DNS only**.
   - **TTL:** einen für Ihre Anforderungen geeigneten Wert.
5. Speichern Sie den Eintrag.

Sie können das manuelle Anlegen überspringen und stattdessen `--create-record` verwenden, wie in den folgenden Beispielen gezeigt. Konfigurieren Sie für Dual-Stack einen A- und einen AAAA-Eintrag, auch wenn beide denselben Namen verwenden. Das Skript löscht keine DNS-Einträge.

### 2. Zone ID ermitteln

1. Öffnen Sie im Dashboard die Domain, die Sie verwalten möchten.
2. Wechseln Sie zu **Overview** (Übersicht).
3. Suchen Sie das Feld **Zone ID**, üblicherweise im Bereich der API-Informationen, und kopieren Sie den Wert.

Verwechseln Sie die Zone ID nicht mit der Account ID. Jede Zone besitzt eine eigene Kennung.

Referenz: [Konto- und Zonen-IDs ermitteln](https://developers.cloudflare.com/fundamentals/account/find-account-and-zone-ids/).

### 3. API-Token mit eingeschränktem Geltungsbereich erstellen (empfohlen)

Ein Scoped API Token schränkt die Berechtigungen und die zugänglichen Zonen ein. Anders als beim Global API Key muss kein Zugriff auf sämtliche Ressourcen des Benutzers gewährt werden.

1. Öffnen Sie [My Profile > API Tokens](https://dash.cloudflare.com/profile/api-tokens).
2. Klicken Sie auf **Create Token**.
3. Wählen Sie die Vorlage **Edit zone DNS** oder erstellen Sie ein benutzerdefiniertes Token.
4. Vergeben Sie einen aussagekräftigen Namen, beispielsweise Cloudflare DDNS - example.com.
5. Prüfen Sie unter **Permissions** die folgende Berechtigung:

   | Kategorie | Ressource | Berechtigung |
   | --- | --- | --- |
   | Zone | DNS | Edit |

   DNS Edit (in der API-Dokumentation DNS Write genannt) erlaubt das Lesen und Ändern von DNS-Einträgen. Das Skript benötigt keine weiteren administrativen Berechtigungen, da die Zone ID in der Konfiguration angegeben wird.

6. Beschränken Sie den Zugriff unter **Zone Resources**:

   | Regel | Geltungsbereich | Domain |
   | --- | --- | --- |
   | Include | Specific zone | example.com |

   Falls Sie mehrere Konten verwenden, wählen Sie das richtige Konto und die passende Zone aus. Verwenden Sie möglichst getrennte Token für verschiedene Kunden. Vermeiden Sie unnötigen Zugriff auf alle Zonen.

7. Wenn der Rechner eine dynamische öffentliche IP-Adresse besitzt, beschränken Sie das Token unter **Client IP Address Filtering** nicht auf die aktuelle öffentliche IP. Ein Adresswechsel könnte sonst die Authentifizierung des Skripts verhindern. Verwenden Sie diese Einschränkung nur bei einer geeigneten, stabilen ausgehenden IP-Adresse.
8. Legen Sie optional die Gültigkeitsdauer des Tokens fest und planen Sie die Erneuerung vor Ablauf.
9. Wechseln Sie zur Zusammenfassung, prüfen Sie Berechtigungen und Geltungsbereich und bestätigen Sie mit **Create Token**.
10. Kopieren Sie den geheimen Token-Wert und bewahren Sie ihn sicher auf. Cloudflare zeigt den ursprünglichen geheimen Wert anschließend nicht erneut an.

> [!IMPORTANT]
> Die Berechtigung DNS Edit gilt für sämtliche DNS-Einträge der autorisierten Zone, nicht nur für den im Skript konfigurierten Host. Wählen Sie den kleinstmöglichen Geltungsbereich und veröffentlichen Sie niemals ein Token in einem Repository.

Offizielle Referenz: [Create API token](https://developers.cloudflare.com/fundamentals/api/get-started/create-token/).

### 4. Record ID ermitteln

Die Record ID kennzeichnet einen bestimmten DNS-Eintrag innerhalb einer Zone. A- und AAAA-Einträge besitzen unterschiedliche IDs, auch wenn sie denselben Namen haben.

Dieses Feld ist optional: Lassen Sie `record_id` leer, damit das Skript den Eintrag anhand von Name und Typ sucht. Gibt es mehrere Einträge mit demselben Namen und Typ, geben Sie die genaue ID an. Für die manuelle Abfrage steht das folgende interaktive Hilfsskript zur Verfügung, das das Token abfragt, ohne es auf dem Bildschirm anzuzeigen.

Führen Sie `get-record-id.py` aus:

~~~bash
python get-record-id.py
~~~

Geben Sie die abgefragten Informationen ein: Zone ID, vollständiger DNS-Name, Eintragstyp (A oder AAAA) und API-Token. Das Hilfsskript zeigt seine Eingabeaufforderungen und Ergebnisse derzeit auf Portugiesisch an. Beispielausgabe (fiktive Werte):

~~~text
Record ID: 00000000000000000000000000000001
Tipo: A | Nome: vpn.example.com | IP: 192.0.2.10
~~~

Kopieren Sie bei Bedarf die angezeigte Record ID in die INI-Datei. Werden mehrere Ergebnisse zurückgegeben, identifizieren Sie den richtigen Eintrag anhand seiner aktuellen IP-Adresse. Werden keine Ergebnisse gefunden, prüfen Sie den vollständigen DNS-Namen, den Typ, die Zone und ob der Eintrag existiert.

Offizielle Referenz: [List DNS Records](https://developers.cloudflare.com/api/resources/dns/subresources/records/methods/list/).

## Konfiguration

Kopieren Sie [config.example.ini](config.example.ini) nach `config.ini` und passen Sie die Werte an Ihre Installation an. Speichern Sie die Datei in UTF-8.

Jeder Abschnitt der INI-Datei entspricht einem DNS-Eintrag. Die IDs in den Beispielen sind fiktiv; ersetzen Sie diese durch die tatsächlichen 32-stelligen hexadezimalen Kennungen.

### Konfigurationsfelder

| Feld | Beschreibung |
| --- | --- |
| `zone_id` | Kennung der Cloudflare-Zone. Pflichtfeld. |
| `record_id` | Kennung des DNS-Eintrags. Optional; fehlt das Feld oder ist es leer, erfolgt die Suche anhand von Name und Typ. |
| `host_record` | Vollständiger DNS-Name, beispielsweise vpn.example.com. Pflichtfeld. |
| `record_type` | A oder AAAA. Optional, wenn der Abschnittsname auf ipv4 oder ipv6 endet. |
| `api_token` | Direkt in der INI-Datei angegebenes API-Token. |
| `api_token_env` | Name der Umgebungsvariablen, die das API-Token enthält. |
| `x_auth_email` | E-Mail-Adresse des Kontos (ältere Authentifizierungsmethode). |
| `x_auth_key` | Global API Key (ältere Authentifizierungsmethode). |
| `x_auth_email_env` | Name der Umgebungsvariablen, die die E-Mail-Adresse enthält. |
| `x_auth_key_env` | Name der Umgebungsvariablen, die den Global API Key enthält. |

**Wählen Sie genau eine Methode zur Angabe des Tokens:** Mit `api_token = YOUR_API_TOKEN` fügen Sie das eigentliche Token in die lokale INI-Datei ein. Mit `api_token_env = CLOUDFLARE_API_TOKEN` geben Sie dagegen den Namen einer zuvor gesetzten Umgebungsvariablen an. Kommentieren Sie die jeweils andere Option aus oder entfernen Sie sie; verwenden Sie nicht beide gleichzeitig. Dies gilt ebenfalls für jedes entsprechende Feldpaar der älteren Authentifizierungsmethode. Ein konfiguriertes API-Token hat Vorrang vor den älteren Zugangsdaten; entfernen Sie diese nach der Migration.

Fehlt `record_type`, wird die IP-Adressfamilie aus der Endung ipv4 oder ipv6 des Abschnittsnamens abgeleitet. Ein ausdrücklich angegebenes `record_type` hat Vorrang.

### Beispiel 1 — IPv4 mit API-Token in der INI-Datei

~~~ini
[vpn_ipv4]
zone_id = 00000000000000000000000000000001
record_id = 00000000000000000000000000000002
host_record = vpn.example.com
api_token = YOUR_API_TOKEN
~~~

Dies ist die einfachste Option für eine lokale Konfigurationsdatei mit eingeschränkten Zugriffsrechten. Hinterlegen Sie niemals ein echtes Token in der öffentlichen Beispieldatei.

### Beispiel 2 — IPv6 mit Umgebungsvariable

~~~ini
[server_ipv6]
zone_id = 00000000000000000000000000000001
record_id = 00000000000000000000000000000003
host_record = server.example.com
api_token_env = CLOUDFLARE_API_TOKEN
~~~

Geben Sie in der INI-Datei den Namen der Variable an, nicht ihren Wert. Stellen Sie die Variable vor der Ausführung des Skripts in der Prozessumgebung bereit.

**Linux und macOS (Bash):**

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

Diese Variablen werden in der aktuellen Sitzung gesetzt und an die daraus gestarteten Prozesse vererbt. Stellen Sie sie für eine geplante Aufgabe in deren eigener Umgebung bereit oder verwenden Sie eine geschützte INI-Datei. Das Skript lädt `.env`-Dateien nicht automatisch.

Um die Variable anschließend zu entfernen, verwenden Sie unter Bash `unset CLOUDFLARE_API_TOKEN` oder unter PowerShell `Remove-Item Env:CLOUDFLARE_API_TOKEN`.

### Beispiel 3 — Dual-Stack (IPv4 und IPv6)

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

Jeder Eintrag hat eine eigene Record ID. Das Token kann von mehreren Einträgen derselben autorisierten Zone gemeinsam verwendet werden.

### Beispiel 4 — Mehrere Domains und Konten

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

Jeder Abschnitt besitzt eigene Zugangsdaten und kann auf ein anderes Konto oder eine andere Zone verweisen. Wenn `record_type` angegeben ist, können die Abschnittsnamen frei gewählt werden.

**Hinweis:** Alle Einträge derselben IP-Adressfamilie erhalten die öffentliche Adresse, die vom ausführenden Rechner aus ermittelt wurde. Um physische Standorte mit unterschiedlichen Internetanschlüssen zu aktualisieren, führen Sie das Skript an jedem Standort mit der jeweiligen Konfiguration aus.

### Beispiel 5 — Abwärtskompatibilität mit dem Global API Key

~~~ini
[ipv4]
zone_id = 00000000000000000000000000000001
record_id = 00000000000000000000000000000002
host_record = vpn.example.com
x_auth_email = user@example.com
x_auth_key = YOUR_GLOBAL_API_KEY
~~~

Die ältere Authentifizierungsmethode wird weiterhin unterstützt. Das Skript protokolliert einen Hinweis, der stattdessen ein API-Token mit eingeschränktem Geltungsbereich empfiehlt.

### Beispiel 6 — DNS-Eintrag automatisch suchen oder anlegen

~~~ini
[new_ipv4]
zone_id = 00000000000000000000000000000001
record_id =
host_record = new.example.com
api_token = YOUR_API_TOKEN
~~~

Ist `record_id` leer, sucht das Skript in der angegebenen Zone nach dem exakten DNS-Namen und Typ. Gibt es genau einen passenden Eintrag, wird dieser wie gewohnt aktualisiert. Gibt es mehrere, muss die Record ID ausdrücklich angegeben werden, damit nicht versehentlich der falsche Eintrag geändert wird.

Anlegen des Eintrags simulieren:

~~~bash
python cloudflare_ddns.py -s new_ipv4 --create-record --dry-run
~~~

Den Eintrag anlegen, falls er noch nicht existiert (oder aktualisieren, falls er bereits existiert):

~~~bash
python cloudflare_ddns.py -s new_ipv4 --create-record
~~~

Neue Einträge verwenden die ermittelte öffentliche IP-Adresse, einen automatischen TTL und **DNS only** (Proxy deaktiviert). Passen Sie bei Bedarf anschließend Proxy und TTL im Dashboard an; spätere Aktualisierungen erhalten diese Einstellungen. Das Skript protokolliert die ID des gefundenen oder neu angelegten Eintrags und ändert die INI-Datei nicht. Sie können die ID leer lassen, um den Eintrag bei jeder Ausführung zu suchen.

Falls eine ausdrücklich konfigurierte ID nicht mehr existiert, ermöglicht `--create-record` nach einer entsprechenden Fehlermeldung eine erneute Suche nach Name und Typ. Korrigieren Sie die ID in der INI-Datei oder lassen Sie sie für spätere Durchläufe leer. Authentifizierungs-, Berechtigungs- und Netzwerkfehler werden nicht als fehlender Eintrag interpretiert. Ohne diese Option werden keine Einträge angelegt.

### Migration vom ursprünglichen Skript

Wenn Sie bisher `atualiza-ip-cloudflare.py` aus dem [ursprünglichen Repository](https://github.com/renatomb/scripts_python) verwendet haben:

1. Installieren Sie die aktuelle Version gemäß den Anweisungen in dieser README.
2. Kopieren Sie Ihre bestehende Datei `cfg_atualiza-ip.ini` nach `config.ini` oder wählen Sie diese mit `--config` aus.
3. Führen Sie das Skript zunächst mit `--dry-run` aus.
4. Prüfen Sie die Ergebnisse und aktualisieren Sie bei korrekter Funktion den Befehl Ihrer geplanten Aufgabe.
5. Ersetzen Sie den Global API Key möglichst durch ein API-Token mit eingeschränktem Geltungsbereich.

Bei der Migration einer gültigen älteren Konfiguration müssen die vorhandenen Abschnittsnamen und Felder nicht geändert werden.

## Verwendung und Kommandozeilenoptionen

Standardmäßig wird `config.ini` im aktuellen Arbeitsverzeichnis gesucht, nicht zwingend im Verzeichnis des Skripts.

Testen Sie zunächst die Konfiguration, ohne DNS-Einträge zu ändern:

~~~bash
python cloudflare_ddns.py --dry-run -v
~~~

Wenn alles bereit ist, führen Sie das Skript wie gewohnt aus:

~~~bash
python cloudflare_ddns.py
~~~

### Verfügbare Optionen

| Option | Beschreibung |
| --- | --- |
| `-h, --help` | Zeigt die Kommandozeilenhilfe an. |
| `--version` | Zeigt die Version des Skripts an. |
| `-c, --config FILE` | Wählt die INI-Datei aus. Standard: config.ini. |
| `-s, --section SECTION` | Verarbeitet nur den angegebenen Abschnitt. Kann zur Auswahl mehrerer Abschnitte wiederholt werden. |
| `--timeout SECONDS` | Positiver Verbindungs-/Lese-Timeout pro HTTP-Anfrage. Standard: 10 Sekunden. |
| `--dry-run` | Fragt die Dienste zur IP-Ermittlung und die API ab, ohne DNS-Einträge zu ändern. |
| `--create-record` | Legt nach einer Suche anhand von Name und Typ einen fehlenden Eintrag an. Mit --dry-run kombinierbar. |
| `--log-file FILE` | Schreibt Protokolle zusätzlich zur Standardfehlerausgabe (stderr) in eine Datei und hängt sie an deren Ende an. |
| `-v, --verbose` | Aktiviert ausführliche Diagnosemeldungen. |

### Beispiele

Version und Hilfe anzeigen:

~~~bash
python cloudflare_ddns.py --version
python cloudflare_ddns.py --help
~~~

Eine andere Konfigurationsdatei verwenden:

~~~bash
python cloudflare_ddns.py --config customer01.ini
~~~

Einen einzelnen Eintrag auswählen:

~~~bash
python cloudflare_ddns.py --section server_ipv4
~~~

Zwei Abschnitte auswählen:

~~~bash
python cloudflare_ddns.py -s server_ipv4 -s server_ipv6
~~~

Eine Aktualisierung mit längerem Timeout simulieren:

~~~bash
python cloudflare_ddns.py -c config.ini --timeout 20 --dry-run -v
~~~

Protokolle in einer Datei speichern:

~~~bash
python cloudflare_ddns.py --log-file ddns.log
~~~

Mehrere Optionen kombinieren:

~~~bash
python cloudflare_ddns.py -c customer01.ini -s vpn_ipv4 --timeout 15 --log-file customer01.log
~~~

Der Simulationsmodus erfordert eine Netzwerkverbindung und gültige Zugangsdaten. Er zeigt an, was aktualisiert oder mit `--create-record` angelegt würde, prüft jedoch nicht die tatsächliche Schreibberechtigung und sendet keine PATCH- oder POST-Anfragen.

### Protokollierung

Beispielhafte Ausgaben:

~~~text
2026-11-28 12:00:00 INFO [vpn_ipv4] vpn.example.com unchanged (198.51.100.10)
2026-11-28 12:05:00 INFO [vpn_ipv4] vpn.example.com updated: 198.51.100.10 -> 198.51.100.20
2026-11-28 12:05:00 INFO Completed: 1 successful, 0 failed
~~~

Das Hauptskript gibt Meldungen auf Englisch aus. Die Betriebsprotokolle enthalten weder API-Token noch Global API Key oder die unverarbeiteten HTTP-Antwortinhalte. Sie können jedoch Hostnamen und IP-Adressen enthalten.

### Exit-Codes

| Code | Bedeutung |
| --- | --- |
| 0 | Alle ausgewählten Abschnitte wurden erfolgreich verarbeitet, einschließlich unveränderter Einträge und erfolgreicher Simulationen. |
| 1 | Bei mindestens einem Abschnitt ist ein Betriebsfehler aufgetreten. Die übrigen Abschnitte werden weiterhin verarbeitet. |
| 2 | Fehler der globalen Konfiguration oder Initialisierung, nicht zugängliche Protokolldatei oder ungültige Argumente. |

Unter Bash prüfen Sie den Exit-Code unmittelbar nach der Ausführung mit `echo $?`, unter PowerShell mit `$LASTEXITCODE`.

## Automatische Ausführung

Cloudflare DDNS führt pro Aufruf einen Aktualisierungsdurchlauf aus. Verwenden Sie cron oder die Windows-Aufgabenplanung für regelmäßige Ausführungen.

### Linux (cron)

Angenommen, das Skript ist unter `/opt/cloudflare-ddns` installiert, mit einer virtuellen Umgebung unter `.venv` und einer geschützten lokalen INI-Datei:

~~~bash
crontab -e
~~~

Beispiel: Ausführung alle fünf Minuten.

~~~cron
*/5 * * * * /opt/cloudflare-ddns/.venv/bin/python /opt/cloudflare-ddns/cloudflare_ddns.py --config /opt/cloudflare-ddns/config.ini --log-file /opt/cloudflare-ddns/ddns.log
~~~

Passen Sie die Pfade an und verwenden Sie ein Konto ohne Administratorrechte, das Lesezugriff auf die Konfiguration und Schreibzugriff auf die Protokolldatei hat. Falls Sie Umgebungsvariablen verwenden, stellen Sie diese dem von cron gestarteten Prozess auf sichere Weise bereit; Ihre interaktive Sitzung wird nicht automatisch vererbt.

Verwenden Sie unseren [Online-Crontab-Generator](https://rmbinformatica.com.br/crontab/), um weitere Zeitpläne zu erstellen.

### Windows (Aufgabenplanung)

1. Öffnen Sie die **Aufgabenplanung** (taskschd.msc).
2. Wählen Sie **Aufgabe erstellen** und vergeben Sie einen Namen, beispielsweise Cloudflare DDNS.
3. Erstellen Sie auf der Registerkarte **Trigger** einen täglichen Trigger, der alle fünf Minuten auf unbestimmte Zeit wiederholt wird.
4. Fügen Sie auf der Registerkarte **Aktionen** eine Aktion vom Typ **Programm starten** hinzu.
5. Konfigurieren Sie die folgenden Felder und passen Sie die Pfade bei Bedarf an:

   | Feld | Beispiel |
   | --- | --- |
   | Programm/Skript | C:\cloudflare-ddns\.venv\Scripts\python.exe |
   | Argumente hinzufügen | "C:\cloudflare-ddns\cloudflare_ddns.py" --config "C:\cloudflare-ddns\config.ini" --log-file "C:\cloudflare-ddns\ddns.log" |
   | Starten in | C:\cloudflare-ddns |

6. Konfigurieren Sie die Aufgabe so, dass keine weitere Instanz gestartet wird, solange die vorherige noch läuft.
7. Verwenden Sie ein Konto mit den erforderlichen Dateiberechtigungen, ohne Administratorrechte anzufordern.
8. Speichern Sie die Aufgabe, starten Sie sie manuell über die Aufgabenplanung und prüfen Sie das Ergebnis sowie die Protokolle.

Wenn Sie `api_token_env` verwenden, stellen Sie sicher, dass das Konto und die Umgebung der Aufgabe Zugriff auf die Variable haben. Ein in einer interaktiven PowerShell-Sitzung gesetztes Token steht der geplanten Aufgabe nicht automatisch zur Verfügung.

### macOS

Sie können launchd oder cron verwenden. Geben Sie die absoluten Pfade zum Python-Interpreter, Skript, zur INI-Datei und zur Protokolldatei an, nach denselben Grundsätzen wie in den vorherigen Beispielen.

## Sicherheit und Einschränkungen

- Bevorzugen Sie API-Token, die auf die benötigte Zone beschränkt sind, und vermeiden Sie bei Neuinstallationen den Global API Key.
- Veröffentlichen Sie niemals Zugangsdaten, auch nicht in individuell benannten INI-Dateien. Die Datei `.gitignore` schließt `config.ini`, `cfg_atualiza-ip.ini` und `.env` aus, jedoch nicht automatisch alle INI-Dateien mit anderen Namen oder bereits von Git erfasste Dateien.
- Beschränken Sie unter Linux/macOS den Zugriff auf die Konfigurationsdatei mit `chmod 600 config.ini`. Unter Windows beschränken Sie die NTFS-Berechtigungen auf das ausführende Konto und autorisierte Administratoren.
- Falls Zugangsdaten offengelegt werden, widerrufen Sie diese unverzüglich und erstellen Sie neue. Das Löschen einer Datei oder eines Commits macht ein Geheimnis nicht ungültig.
- Das Skript ermittelt die öffentliche IP-Adresse über externe Dienste: ipify, ipinfo.io und SeeIP, abhängig von der IP-Adressfamilie. Diese Dienste erhalten die Quell-IP-Adresse der Anfrage, aber keine Cloudflare-Zugangsdaten.
- Die Ermittlung verwendet die ausgehende Netzwerkroute des Prozesses. VPNs, Proxys, mehrere Internetanschlüsse oder CGNAT können dazu führen, dass eine andere als die erwartete Adresse ermittelt wird.
- DDNS stellt keine dedizierte öffentliche IP-Adresse bereit, umgeht kein CGNAT, öffnet keine Ports, ändert keine Firewall-Regeln und stellt keine IPv6-Konnektivität her.
- Die ermittelte IPv6-Adresse ist die öffentliche Adresse, die der Rechner für die Verbindung zum externen Dienst verwendet. Stellen Sie sicher, dass diese Adresse für eingehende Verbindungen vorgesehen ist, insbesondere bei Verwendung temporärer Privacy-Adressen.
- Bei DNS-Einträgen mit aktiviertem Proxy können öffentliche DNS-Abfragen IP-Adressen von Cloudflare statt der Ursprungs-IP zurückgeben. Das Skript fragt die API ab und verlässt sich nicht allein auf die öffentliche DNS-Auflösung.
- Das Skript führt selbst kein Failover zwischen Internetanbietern durch und ermöglicht keine Auswahl der ausgehenden Netzwerkschnittstelle pro Abschnitt.
- Protokolldateien werden fortlaufend ergänzt. Richten Sie bei regelmäßiger Ausführung eine externe Logrotation ein.

## Fehlerbehebung

| Meldung/Symptom | Was zu prüfen ist |
| --- | --- |
| Could not read configuration file | Prüfen Sie den Pfad zur INI-Datei, die UTF-8-Kodierung und die Leseberechtigungen. |
| Missing configuration option | Prüfen Sie die Pflichtfelder des Abschnitts. |
| Environment variable ... is missing or empty | Setzen Sie die Variable in der Umgebung des Prozesses, der das Skript ausführt. |
| HTTP status 401 oder 403 | Prüfen Sie die Zugangsdaten, deren Gültigkeit, den Zonen-Geltungsbereich, die DNS-Berechtigungen und mögliche Einschränkungen der Quell-IP. |
| HTTP status 404 | Prüfen Sie die Kennungen der Zone und des Eintrags. |
| DNS record not found | Prüfen Sie Name und Typ oder verwenden Sie --create-record, um den Eintrag anzulegen. |
| Multiple matching DNS records | Führen Sie get-record-id.py aus und geben Sie die genaue Record ID in der INI-Datei an. |
| Acesso negado (Zugriff verweigert in get-record-id.py) | Prüfen Sie Gültigkeit, Geltungsbereich und DNS Read/Edit-Berechtigungen des Tokens; das Hilfsskript zeigt den HTTP-Status sowie gegebenenfalls Cloudflare-Fehlercodes an. |
| HTTP status 429 | Verringern Sie die Ausführungsfrequenz und prüfen Sie die API-Limits. |
| Could not discover a valid public IPv4/IPv6 address | Prüfen Sie die Konnektivität der jeweiligen IP-Adressfamilie, Firewall-Regeln und den Zugriff auf externe Dienste. |
| Cloudflare record ... does not match configuration | Prüfen Sie die ID, den vollständigen DNS-Namen und den Eintragstyp. |
| unchanged | Die gespeicherte Adresse entspricht bereits der öffentlichen IP-Adresse. Dies ist kein Fehler. |
| would change | Die Simulation hat eine Änderung erkannt, ohne den Eintrag zu ändern. |

Zur Diagnose führen Sie Folgendes aus:

~~~bash
python cloudflare_ddns.py --dry-run --verbose
~~~

## Tests

Die Unit-Tests verwenden das Modul `unittest` aus der Python-Standardbibliothek und simulieren HTTP-Anfragen. Sie benötigen keine echten Token und ändern keine DNS-Einträge.

Führen Sie nach Installation der Abhängigkeiten im Hauptverzeichnis des Repositorys den folgenden Befehl aus:

~~~bash
python -m unittest discover -s tests -v
~~~

Der [GitHub Actions](https://github.com/rmbinformatica/cloudflare-ddns/actions)-Workflow ist für die Ausführung der Tests unter Linux, Windows und macOS konfiguriert.

## Mitwirkung und Lizenz

Vorschläge, Korrekturen und Beiträge sind willkommen. Erstellen Sie ein [Issue](https://github.com/rmbinformatica/cloudflare-ddns/issues) oder reichen Sie einen Pull Request ein. Entfernen Sie bei Fehlermeldungen Zugangsdaten, Adressen und andere vertrauliche Informationen aus Ihren Beispielen.

Das Projekt steht unter der [MIT-Lizenz](LICENSE).

**Autor:** [Renato Monteiro Batista](https://github.com/renatomb)  
**Projektpflege:** [RMB Informática](https://rmbinformatica.com)  
**Offizielles Repository:** [rmbinformatica/cloudflare-ddns](https://github.com/rmbinformatica/cloudflare-ddns)

Dieses Projekt ist unabhängig und steht in keiner offiziellen Verbindung zu Cloudflare.
