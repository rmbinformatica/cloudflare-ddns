# Cloudflare DDNS

[Português (Brasil)](README.md) | [English](README.en.md) | **Italiano** | [Français](README.fr.md) | [Deutsch](README.de.md) | [Español](README.es.md)

![Versione](https://img.shields.io/badge/versione-1.2.0-blue)
[![Licenza MIT](https://img.shields.io/badge/licenza-MIT-green)](LICENSE)
[![Tests](https://github.com/rmbinformatica/cloudflare-ddns/actions/workflows/tests.yml/badge.svg)](https://github.com/rmbinformatica/cloudflare-ddns/actions/workflows/tests.yml)

Uno strumento leggero per l'aggiornamento del DNS dinamico (DDNS) su Cloudflare, sviluppato in Python per amministratori di sistema, fornitori di servizi IT gestiti (MSP), server locali e ambienti self-hosted.

Mantieni i tuoi record DNS sincronizzati con l'indirizzo IP pubblico della tua connessione Internet, anche quando il provider lo modifica. Un unico script può aggiornare record IPv4 e IPv6 appartenenti a diversi domini, zone DNS e account Cloudflare.

Sviluppato da [Renato Monteiro Batista](https://github.com/renatomb) e mantenuto da [RMB Informática](https://rmbinformatica.com).

## Indice

- [Funzionalità](#funzionalità)
- [Requisiti](#requisiti)
- [Installazione](#installazione)
- [Configurazione di Cloudflare](#configurazione-di-cloudflare)
- [Configurazione](#configurazione)
- [Utilizzo e opzioni della riga di comando](#utilizzo-e-opzioni-della-riga-di-comando)
- [Pianificazione automatica](#pianificazione-automatica)
- [Sicurezza e limitazioni](#sicurezza-e-limitazioni)
- [Risoluzione dei problemi](#risoluzione-dei-problemi)
- [Test](#test)
- [Contributi e licenza](#contributi-e-licenza)

## Funzionalità

- Supporto per record DNS di tipo A (IPv4) e AAAA (IPv6).
- Gestione di più record, zone, domini e account in un unico file di configurazione INI.
- Autenticazione tramite token API con ambito di accesso limitato e retrocompatibilità con la Global API Key.
- Credenziali configurabili per ogni sezione, direttamente nel file INI o tramite variabili d'ambiente.
- Ricerca automatica dell'ID del record per nome e tipo quando non è specificato, con creazione facoltativa tramite `--create-record`.
- Verifica del record DNS esistente prima dell'aggiornamento: se l'indirizzo IP non è cambiato, non viene effettuata alcuna scrittura.
- Aggiornamenti parziali tramite PATCH, inviando soltanto il nuovo indirizzo IP e preservando le altre proprietà del record.
- Validazione dell'IP pubblico e verifica dell'ID, del nome e del tipo del record prima della scrittura.
- Servizi alternativi per il rilevamento dell'IP e memorizzazione temporanea dell'indirizzo per ciascuna famiglia IP durante l'esecuzione.
- Timeout HTTP configurabili, gestione degli errori e prosecuzione dell'elaborazione delle altre sezioni in caso di errore operativo.
- Modalità di simulazione (dry-run), selezione delle sezioni, log e codici di uscita.
- Esecuzione su Linux, Windows e macOS, senza Docker né servizi in esecuzione permanente.

### Come funziona

1. Lo script legge il file di configurazione.
2. Rileva e valida l'indirizzo pubblico della famiglia IP corrispondente.
3. Interroga l'API di Cloudflare per individuare il record DNS tramite ID oppure nome e tipo. Se il record non esiste, può crearlo quando è attiva l'opzione `--create-record`.
4. Confronta gli indirizzi. Se coincidono, lascia il record invariato.
5. Se sono diversi, invia soltanto il campo `content` tramite PATCH e verifica la risposta.
6. Registra l'esito e passa alla sezione successiva.

Ogni esecuzione termina dopo aver elaborato le sezioni selezionate. Per gli aggiornamenti periodici, utilizza lo strumento di pianificazione del sistema operativo.

## Requisiti

- Python 3.10 o successivo (le versioni 3.10 e 3.13 sono incluse nella matrice di test del progetto).
- Libreria Python `requests`.
- Connettività HTTPS verso l'API di Cloudflare e i servizi di rilevamento dell'IP pubblico.
- Una zona DNS gestita da Cloudflare. I record A e AAAA possono essere creati dallo script tramite `--create-record`.
- Accesso autorizzato all'API di Cloudflare.

## Installazione

Clona il repository:

~~~bash
git clone https://github.com/rmbinformatica/cloudflare-ddns.git
cd cloudflare-ddns
~~~

### Linux e macOS

Si consiglia di utilizzare un ambiente virtuale:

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

Negli esempi seguenti, il comando `python` presuppone che l'ambiente virtuale sia attivo o che l'interprete corretto sia presente nel PATH. Su Windows, se preferisci non attivare l'ambiente virtuale, sostituisci `python` con `.\.venv\Scripts\python.exe`.

## Configurazione di Cloudflare

### 1. Crea o individua il record DNS

1. Accedi alla [dashboard di Cloudflare](https://dash.cloudflare.com/).
2. Seleziona l'account e il dominio che desideri aggiornare.
3. Vai alla sezione **DNS > Records** (Record DNS).
4. Se il record non esiste, seleziona **Add record** e configura:
   - **Type:** A per IPv4 o AAAA per IPv6.
   - **Name:** il sottodominio desiderato (ad esempio `vpn`) oppure `@` per il dominio principale.
   - **IP address:** l'indirizzo IP attuale del servizio.
   - **Proxy status:** scegli l'impostazione adatta alla tua applicazione. Per l'accesso diretto tramite VPN o SSH, in genere seleziona **DNS only**.
   - **TTL:** scegli un valore adeguato alle tue esigenze.
5. Salva il record.

Puoi saltare la creazione manuale e utilizzare `--create-record`, come illustrato negli esempi successivi. Per una configurazione dual-stack, configura un record A e un record AAAA, anche se entrambi utilizzano lo stesso nome. Lo script non elimina record.

### 2. Ottieni lo Zone ID

1. Nella dashboard, apri il dominio che desideri gestire.
2. Vai alla sezione **Overview** (Panoramica).
3. Individua il campo **Zone ID**, generalmente nell'area delle informazioni API, e copiane il valore.

Non confondere lo Zone ID con l'Account ID. Ogni zona ha un proprio identificativo.

Riferimento: [Come trovare gli identificativi di account e zona](https://developers.cloudflare.com/fundamentals/account/find-account-and-zone-ids/).

### 3. Crea un token API con ambito limitato (consigliato)

Un token API con ambito limitato (Scoped API Token) restringe le autorizzazioni e le zone accessibili tramite la credenziale. A differenza della Global API Key, non richiede l'accesso a tutte le risorse dell'utente.

1. Vai a [My Profile > API Tokens](https://dash.cloudflare.com/profile/api-tokens).
2. Fai clic su **Create Token**.
3. Seleziona il modello **Edit zone DNS** oppure crea un token personalizzato.
4. Assegna un nome riconoscibile, ad esempio Cloudflare DDNS - example.com.
5. Nella sezione **Permissions**, verifica la seguente autorizzazione:

   | Categoria | Risorsa | Autorizzazione |
   | --- | --- | --- |
   | Zone | DNS | Edit |

   L'autorizzazione DNS Edit (denominata DNS Write nella documentazione dell'API) consente di consultare e modificare i record DNS. Lo script non richiede ulteriori autorizzazioni amministrative, poiché lo Zone ID viene fornito nella configurazione.

6. Nella sezione **Zone Resources**, limita l'accesso:

   | Regola | Ambito | Dominio |
   | --- | --- | --- |
   | Include | Specific zone | example.com |

   Se disponi di più account, seleziona l'account e la zona corretti. Per clienti diversi, preferisci token separati. Evita di autorizzare tutte le zone se non è necessario.

7. Se il computer dispone di un indirizzo IP pubblico dinamico, non limitare il token all'IP pubblico attuale tramite **Client IP Address Filtering**: una variazione dell'IP potrebbe impedire l'autenticazione dello script. Utilizza questa restrizione soltanto se disponi di un indirizzo IP di uscita stabile e appropriato.
8. Facoltativamente, imposta il periodo di validità del token e pianificane il rinnovo prima della scadenza.
9. Prosegui alla schermata di riepilogo, verifica le autorizzazioni e l'ambito, quindi conferma con **Create Token**.
10. Copia il valore segreto del token e conservalo in un luogo sicuro. Cloudflare non mostrerà nuovamente il segreto originale dopo questo passaggio.

> [!IMPORTANT]
> L'autorizzazione DNS Edit riguarda i record DNS dell'intera zona autorizzata, non soltanto l'host configurato nello script. Utilizza l'ambito più ristretto possibile e non pubblicare mai il token in un repository.

Riferimento ufficiale: [Create API token](https://developers.cloudflare.com/fundamentals/api/get-started/create-token/).

### 4. Ottieni il Record ID

Il Record ID identifica uno specifico record DNS all'interno della zona. I record A e AAAA hanno identificativi diversi, anche quando condividono lo stesso nome.

Questo campo è facoltativo: lascia `record_id` vuoto e lo script individuerà il record per nome e tipo. Se esistono più record con lo stesso nome e tipo, specifica l'ID esatto. Per effettuare una ricerca manuale, utilizza lo strumento interattivo seguente, che richiede il token senza mostrarlo sullo schermo.

Esegui `get-record-id.py`:

~~~bash
python get-record-id.py
~~~

Inserisci le informazioni richieste: Zone ID, nome DNS completo, tipo di record (A o AAAA) e token API. Attualmente lo strumento mostra le richieste e i risultati in portoghese. Esempio di output (valori fittizi):

~~~text
Record ID: 00000000000000000000000000000001
Tipo: A | Nome: vpn.example.com | IP: 192.0.2.10
~~~

Se lo desideri, copia il Record ID visualizzato nel file INI. Se vengono restituiti più risultati, individua quello corretto verificando anche l'indirizzo IP attuale. Se non viene restituito alcun risultato, verifica il nome DNS completo, il tipo, la zona e l'esistenza del record.

Riferimento ufficiale: [List DNS Records](https://developers.cloudflare.com/api/resources/dns/subresources/records/methods/list/).

## Configurazione

Copia [config.example.ini](config.example.ini) in `config.ini` e modifica i valori in base alla tua installazione. Salva il file con codifica UTF-8.

Ogni sezione del file INI rappresenta un record DNS. Gli identificativi negli esempi sono fittizi: sostituiscili con gli ID reali, composti da 32 caratteri esadecimali.

### Campi di configurazione

| Campo | Descrizione |
| --- | --- |
| `zone_id` | Identificativo della zona Cloudflare. Obbligatorio. |
| `record_id` | Identificativo del record DNS. Facoltativo; se omesso o vuoto, attiva la ricerca per nome e tipo. |
| `host_record` | Nome DNS completo, ad esempio vpn.example.com. Obbligatorio. |
| `record_type` | A o AAAA. Facoltativo se il nome della sezione termina con ipv4 o ipv6. |
| `api_token` | Token API inserito direttamente nel file INI. |
| `api_token_env` | Nome della variabile d'ambiente contenente il token API. |
| `x_auth_email` | Indirizzo email dell'account (autenticazione legacy). |
| `x_auth_key` | Global API Key (autenticazione legacy). |
| `x_auth_email_env` | Nome della variabile d'ambiente contenente l'indirizzo email. |
| `x_auth_key_env` | Nome della variabile d'ambiente contenente la Global API Key. |

**Scegli una sola modalità per fornire il token:** usa `api_token = YOUR_API_TOKEN` per incollare il token effettivo nel file INI locale, oppure `api_token_env = CLOUDFLARE_API_TOKEN` per indicare il nome di una variabile d'ambiente già definita. Commenta o rimuovi l'altra opzione; non utilizzarle entrambe contemporaneamente. La stessa regola vale per ogni coppia di campi delle credenziali legacy. Il token API ha la precedenza sulle credenziali legacy; rimuovi i vecchi campi dopo la migrazione.

Se `record_type` è omesso, la famiglia IP viene dedotta dal suffisso ipv4 o ipv6 del nome della sezione. Se specificato, `record_type` ha la precedenza.

### Esempio 1 — IPv4 con token API nel file INI

~~~ini
[vpn_ipv4]
zone_id = 00000000000000000000000000000001
record_id = 00000000000000000000000000000002
host_record = vpn.example.com
api_token = YOUR_API_TOKEN
~~~

È l'opzione più semplice per un file di configurazione locale con accesso limitato. Non inserire mai un token reale nel file di esempio pubblico.

### Esempio 2 — IPv6 con variabile d'ambiente

~~~ini
[server_ipv6]
zone_id = 00000000000000000000000000000001
record_id = 00000000000000000000000000000003
host_record = server.example.com
api_token_env = CLOUDFLARE_API_TOKEN
~~~

Nel file INI indica il nome della variabile, non il suo valore. Prima di eseguire lo script, rendi disponibile la variabile nell'ambiente del processo.

**Linux e macOS (Bash):**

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

Queste variabili vengono definite nella sessione corrente ed ereditate dai processi avviati da essa. Per un'attività pianificata, configurale nell'ambiente dell'attività stessa oppure utilizza un file INI protetto. Lo script non carica automaticamente i file `.env`.

Per rimuovere la variabile al termine, utilizza `unset CLOUDFLARE_API_TOKEN` in Bash oppure `Remove-Item Env:CLOUDFLARE_API_TOKEN` in PowerShell.

### Esempio 3 — Dual-stack (IPv4 e IPv6)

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

Ogni record ha il proprio Record ID. Il token può essere condiviso tra i record della stessa zona autorizzata.

### Esempio 4 — Più domini e account

~~~ini
[cliente-a]
record_type = A
zone_id = 00000000000000000000000000000001
record_id = 00000000000000000000000000000002
host_record = vpn.example.com
api_token_env = TOKEN_CLIENTE_A

[cliente-b]
record_type = A
zone_id = 00000000000000000000000000000004
record_id = 00000000000000000000000000000005
host_record = access.example.net
api_token_env = TOKEN_CLIENTE_B
~~~

Ogni sezione dispone di credenziali indipendenti e può riferirsi a un account o a una zona differente. I nomi delle sezioni possono essere scelti liberamente quando si specifica `record_type`.

**Attenzione:** tutti i record della stessa famiglia IP ricevono l'indirizzo pubblico rilevato dal computer su cui viene eseguito lo script. Per aggiornare sedi fisiche con connessioni pubbliche differenti, esegui lo script in ciascuna sede con la relativa configurazione.

### Esempio 5 — Retrocompatibilità con la Global API Key

~~~ini
[ipv4]
zone_id = 00000000000000000000000000000001
record_id = 00000000000000000000000000000002
host_record = vpn.example.com
x_auth_email = user@example.com
x_auth_key = YOUR_GLOBAL_API_KEY
~~~

L'autenticazione legacy è ancora supportata. Lo script registra un avviso che consiglia l'utilizzo di un token API con ambito limitato.

### Esempio 6 — Individuare o creare automaticamente un record DNS

~~~ini
[new_ipv4]
zone_id = 00000000000000000000000000000001
record_id =
host_record = new.example.com
api_token = YOUR_API_TOKEN
~~~

Con `record_id` vuoto, lo script cerca nella zona specificata il nome DNS completo e il tipo esatti. Se trova un solo record corrispondente, lo aggiorna normalmente. Se trova più record, richiede un Record ID esplicito per evitare di modificare quello sbagliato.

Per simulare la creazione:

~~~bash
python cloudflare_ddns.py -s new_ipv4 --create-record --dry-run
~~~

Per creare il record se non esiste (o aggiornarlo se esiste già):

~~~bash
python cloudflare_ddns.py -s new_ipv4 --create-record
~~~

I nuovi record utilizzano l'indirizzo IP pubblico rilevato, il TTL automatico e la modalità **DNS only** (proxy disattivato). Se necessario, modifica successivamente le impostazioni del proxy e del TTL nella dashboard; gli aggiornamenti successivi le preserveranno. Lo script registra nei log l'ID del record trovato o creato e non modifica il file INI. Puoi lasciare l'ID vuoto per cercare il record a ogni esecuzione.

Se un ID esplicitamente configurato non esiste più, `--create-record` consente di cercare nuovamente per nome e tipo dopo una risposta che indica l'assenza del record. Correggi l'ID nel file INI oppure lascialo vuoto per le esecuzioni successive. Gli errori di autenticazione, autorizzazione o rete non vengono interpretati come assenza del record. Nessun record viene creato senza questa opzione.

### Migrazione dallo script originale

Se utilizzavi già `atualiza-ip-cloudflare.py` dal [repository originale](https://github.com/renatomb/scripts_python):

1. Installa la versione attuale seguendo le istruzioni di questo README.
2. Copia il file `cfg_atualiza-ip.ini` esistente in `config.ini`, oppure selezionalo tramite `--config`.
3. Esegui inizialmente lo script con `--dry-run`.
4. Verifica i risultati e, se corretti, aggiorna il comando della tua attività pianificata.
5. Quando possibile, sostituisci la Global API Key con un token API ad ambito limitato.

Non è necessario modificare i nomi delle sezioni o i campi esistenti per migrare una configurazione legacy valida.

## Utilizzo e opzioni della riga di comando

Per impostazione predefinita, `config.ini` viene letto dalla directory di lavoro corrente, che non coincide necessariamente con la directory dello script.

Verifica innanzitutto la configurazione senza modificare il DNS:

~~~bash
python cloudflare_ddns.py --dry-run -v
~~~

Quando sei pronto, esegui normalmente lo script:

~~~bash
python cloudflare_ddns.py
~~~

### Opzioni disponibili

| Opzione | Descrizione |
| --- | --- |
| `-h, --help` | Mostra la guida della riga di comando. |
| `--version` | Mostra la versione dello script. |
| `-c, --config FILE` | Seleziona il file INI. Predefinito: config.ini. |
| `-s, --section SECTION` | Elabora soltanto la sezione specificata. Può essere ripetuta per selezionare più sezioni. |
| `--timeout SECONDS` | Timeout positivo di connessione/lettura per richiesta HTTP. Predefinito: 10 secondi. |
| `--dry-run` | Interroga i servizi di rilevamento e l'API senza modificare il DNS. |
| `--create-record` | Crea un record mancante dopo una ricerca per nome e tipo. Può essere combinata con --dry-run. |
| `--log-file FILE` | Aggiunge i log a un file, oltre a scriverli sullo standard error (stderr). |
| `-v, --verbose` | Abilita i messaggi diagnostici dettagliati. |

### Esempi

Mostrare la versione e la guida:

~~~bash
python cloudflare_ddns.py --version
python cloudflare_ddns.py --help
~~~

Utilizzare un altro file di configurazione:

~~~bash
python cloudflare_ddns.py --config cliente01.ini
~~~

Selezionare un solo record:

~~~bash
python cloudflare_ddns.py --section server_ipv4
~~~

Selezionare due sezioni:

~~~bash
python cloudflare_ddns.py -s server_ipv4 -s server_ipv6
~~~

Simulare un aggiornamento con un timeout maggiore:

~~~bash
python cloudflare_ddns.py -c config.ini --timeout 20 --dry-run -v
~~~

Salvare i log in un file:

~~~bash
python cloudflare_ddns.py --log-file ddns.log
~~~

Combinare più opzioni:

~~~bash
python cloudflare_ddns.py -c cliente01.ini -s vpn_ipv4 --timeout 15 --log-file cliente01.log
~~~

La modalità dry-run richiede connettività di rete e credenziali valide. Indica quali record verrebbero aggiornati o, con `--create-record`, creati, ma non verifica l'effettiva autorizzazione di scrittura né invia richieste PATCH o POST.

### Log

Esempi illustrativi:

~~~text
2026-11-28 12:00:00 INFO [vpn_ipv4] vpn.example.com unchanged (198.51.100.10)
2026-11-28 12:05:00 INFO [vpn_ipv4] vpn.example.com updated: 198.51.100.10 -> 198.51.100.20
2026-11-28 12:05:00 INFO Completed: 1 successful, 0 failed
~~~

Lo script principale emette i messaggi in inglese. I log operativi non includono il token API, la Global API Key o il contenuto integrale delle risposte HTTP. Possono tuttavia contenere nomi host e indirizzi IP.

### Codici di uscita

| Codice | Significato |
| --- | --- |
| 0 | Tutte le sezioni selezionate sono state elaborate correttamente, inclusi i record invariati e le simulazioni riuscite. |
| 1 | Almeno una sezione ha riscontrato un errore operativo. Le altre sezioni vengono comunque elaborate. |
| 2 | Errore di configurazione globale o inizializzazione, file di log inaccessibile oppure argomenti non validi. |

In Bash, verifica il codice di uscita subito dopo l'esecuzione con `echo $?`. In PowerShell, utilizza `$LASTEXITCODE`.

## Pianificazione automatica

Cloudflare DDNS esegue un ciclo di aggiornamento a ogni avvio. Utilizza cron o l'Utilità di pianificazione di Windows per eseguirlo periodicamente.

### Linux (cron)

Ipotizzando un'installazione in `/opt/cloudflare-ddns`, un ambiente virtuale in `.venv` e un file INI locale protetto:

~~~bash
crontab -e
~~~

Esempio di esecuzione ogni cinque minuti:

~~~cron
*/5 * * * * /opt/cloudflare-ddns/.venv/bin/python /opt/cloudflare-ddns/cloudflare_ddns.py --config /opt/cloudflare-ddns/config.ini --log-file /opt/cloudflare-ddns/ddns.log
~~~

Adatta i percorsi e utilizza un account senza privilegi amministrativi, con accesso in lettura alla configurazione e in scrittura al file di log. Se utilizzi variabili d'ambiente, rendile disponibili in modo sicuro al processo avviato da cron, che non eredita automaticamente la sessione interattiva.

Utilizza il nostro [Generatore online di Crontab](https://rmbinformatica.com.br/crontab/) per creare altre pianificazioni.

### Windows (Utilità di pianificazione)

1. Apri **Utilità di pianificazione** (taskschd.msc).
2. Seleziona **Crea attività** e assegna un nome, ad esempio Cloudflare DDNS.
3. Nella scheda **Attivazione**, crea un'attivazione giornaliera che si ripeta ogni cinque minuti, a tempo indeterminato.
4. Nella scheda **Azioni**, aggiungi un'azione di tipo **Avvio programma**.
5. Configura i campi seguenti, adattando i percorsi:

   | Campo | Esempio |
   | --- | --- |
   | Programma/script | C:\cloudflare-ddns\.venv\Scripts\python.exe |
   | Aggiungi argomenti | "C:\cloudflare-ddns\cloudflare_ddns.py" --config "C:\cloudflare-ddns\config.ini" --log-file "C:\cloudflare-ddns\ddns.log" |
   | Avvia in | C:\cloudflare-ddns |

6. Configura l'attività affinché non avvii una nuova istanza se quella precedente è ancora in esecuzione.
7. Utilizza un account con le autorizzazioni necessarie sui file, senza richiedere privilegi amministrativi.
8. Salva l'attività, eseguila manualmente dall'Utilità di pianificazione e verifica il risultato e i log.

Se utilizzi `api_token_env`, assicurati che l'account e l'ambiente dell'attività abbiano accesso alla variabile. Un token impostato in una sessione PowerShell interattiva non sarà automaticamente disponibile all'attività pianificata.

### macOS

Puoi utilizzare launchd o cron. Specifica i percorsi assoluti dell'interprete Python, dello script, del file INI e del file di log, seguendo gli stessi principi degli esempi precedenti.

## Sicurezza e limitazioni

- Preferisci token API limitati alla zona necessaria ed evita la Global API Key nelle nuove installazioni.
- Non pubblicare mai credenziali, comprese quelle contenute in file INI personalizzati. Il file `.gitignore` esclude `config.ini`, `cfg_atualiza-ip.ini` e `.env`, ma non esclude automaticamente tutti i file INI con altri nomi né quelli già tracciati da Git.
- Su Linux/macOS, limita l'accesso al file di configurazione tramite `chmod 600 config.ini`. Su Windows, limita le autorizzazioni NTFS all'account che esegue lo script e agli amministratori autorizzati.
- Se una credenziale viene esposta, revocala immediatamente e generane una nuova. Eliminare un file o un commit non invalida il segreto.
- Lo script rileva l'IP pubblico tramite servizi esterni: ipify, ipinfo.io e SeeIP, a seconda della famiglia IP. Questi servizi ricevono l'indirizzo IP di origine della richiesta, ma non le credenziali Cloudflare.
- Il rilevamento utilizza il percorso di rete in uscita del processo. VPN, proxy, connessioni multiple o CGNAT possono produrre un indirizzo diverso da quello previsto.
- Il DDNS non fornisce un IP pubblico dedicato, non aggira il CGNAT, non apre porte, non modifica le regole del firewall e non crea connettività IPv6.
- L'IPv6 rilevato è l'indirizzo pubblico utilizzato dal computer per connettersi al servizio esterno. Verifica che sia quello destinato a ricevere le connessioni in ingresso, soprattutto quando sono attivi indirizzi temporanei per la privacy.
- Per i record con proxy attivo, le interrogazioni DNS pubbliche possono restituire gli indirizzi IP di Cloudflare anziché l'IP di origine. Lo script interroga l'API, non soltanto il DNS pubblico.
- Lo script non esegue autonomamente il failover tra provider Internet e non consente di selezionare un'interfaccia di uscita per ciascuna sezione.
- I log su file vengono aggiunti in coda; configura una rotazione esterna dei log in caso di esecuzioni periodiche.

## Risoluzione dei problemi

| Sintomo | Cosa verificare |
| --- | --- |
| Could not read configuration file | Verifica il percorso del file INI, la codifica UTF-8 e le autorizzazioni di lettura. |
| Missing configuration option | Verifica i campi obbligatori della sezione. |
| Environment variable ... is missing or empty | Definisci la variabile nell'ambiente del processo che esegue lo script. |
| HTTP status 401 o 403 | Verifica le credenziali, la scadenza, l'ambito della zona, le autorizzazioni DNS e le eventuali restrizioni sull'IP di origine. |
| HTTP status 404 | Verifica gli identificativi della zona e del record. |
| DNS record not found | Verifica il nome e il tipo oppure utilizza --create-record per creare il record. |
| Multiple matching DNS records | Esegui get-record-id.py e specifica il Record ID esatto nel file INI. |
| Acesso negado (accesso negato in get-record-id.py) | Verifica la validità, l'ambito e le autorizzazioni DNS Read/Edit del token; lo strumento mostra lo stato HTTP e gli eventuali codici di errore di Cloudflare. |
| HTTP status 429 | Riduci la frequenza delle esecuzioni e verifica i limiti dell'API. |
| Could not discover a valid public IPv4/IPv6 address | Verifica la connettività della famiglia IP interessata, le regole del firewall e l'accesso ai servizi esterni. |
| Cloudflare record ... does not match configuration | Verifica l'ID, il nome DNS completo e il tipo di record. |
| unchanged | L'indirizzo memorizzato corrisponde già all'IP pubblico. Non è un errore. |
| would change | La modalità di simulazione ha rilevato una modifica senza alterare il record. |

Per la diagnosi, esegui:

~~~bash
python cloudflare_ddns.py --dry-run --verbose
~~~

## Test

I test unitari utilizzano il modulo `unittest` della libreria standard di Python e simulano le richieste HTTP. Non richiedono token reali né modificano i record DNS.

Dalla directory principale del repository, dopo aver installato le dipendenze:

~~~bash
python -m unittest discover -s tests -v
~~~

Il workflow di [GitHub Actions](https://github.com/rmbinformatica/cloudflare-ddns/actions) è configurato per eseguire la suite di test su Linux, Windows e macOS.

## Contributi e licenza

Suggerimenti, correzioni e contributi sono benvenuti. Apri una [issue](https://github.com/rmbinformatica/cloudflare-ddns/issues) oppure invia una pull request. Quando segnali un problema, rimuovi dagli esempi credenziali, indirizzi e altri dati sensibili.

Il progetto è distribuito con [licenza MIT](LICENSE).

**Autore:** [Renato Monteiro Batista](https://github.com/renatomb)  
**Manutenzione:** [RMB Informática](https://rmbinformatica.com)  
**Repository ufficiale:** [rmbinformatica/cloudflare-ddns](https://github.com/rmbinformatica/cloudflare-ddns)

Questo è un progetto indipendente, non ufficialmente affiliato a Cloudflare.
