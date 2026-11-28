# Cloudflare DDNS

[Português (Brasil)](README.md) | [English](README.en.md) | [Italiano](README.it.md) | **Français** | [Deutsch](README.de.md) | [Español](README.es.md)

![Version](https://img.shields.io/badge/version-1.2.0-blue)
[![Licence MIT](https://img.shields.io/badge/licence-MIT-green)](LICENSE)
[![Tests](https://github.com/rmbinformatica/cloudflare-ddns/actions/workflows/tests.yml/badge.svg)](https://github.com/rmbinformatica/cloudflare-ddns/actions/workflows/tests.yml)

Un outil léger de mise à jour du DNS dynamique (DDNS) pour Cloudflare, développé en Python à destination des administrateurs système, des prestataires de services informatiques managés (MSP), des serveurs sur site et des environnements auto-hébergés.

Maintenez vos enregistrements DNS synchronisés avec l'adresse IP publique de votre connexion Internet, même lorsque votre fournisseur d'accès la modifie. Un seul script peut mettre à jour des enregistrements IPv4 et IPv6 appartenant à différents domaines, zones DNS et comptes Cloudflare.

Développé par [Renato Monteiro Batista](https://github.com/renatomb) et maintenu par [RMB Informática](https://rmbinformatica.com).

## Sommaire

- [Fonctionnalités](#fonctionnalités)
- [Prérequis](#prérequis)
- [Installation](#installation)
- [Préparation dans Cloudflare](#préparation-dans-cloudflare)
- [Configuration](#configuration)
- [Utilisation et options de ligne de commande](#utilisation-et-options-de-ligne-de-commande)
- [Planification automatique](#planification-automatique)
- [Sécurité et limites](#sécurité-et-limites)
- [Dépannage](#dépannage)
- [Tests](#tests)
- [Contributions et licence](#contributions-et-licence)

## Fonctionnalités

- Prise en charge des enregistrements DNS A (IPv4) et AAAA (IPv6).
- Gestion de plusieurs enregistrements, zones, domaines et comptes dans un seul fichier de configuration INI.
- Authentification par jeton API à portée limitée et compatibilité avec la clé API globale (Global API Key).
- Identifiants d'authentification propres à chaque section, renseignés directement dans le fichier INI ou via des variables d'environnement.
- Recherche automatique de l'identifiant d'un enregistrement par son nom et son type lorsqu'il est omis, avec création facultative via `--create-record`.
- Consultation de l'enregistrement DNS avant sa mise à jour : aucune écriture si l'adresse IP n'a pas changé.
- Mise à jour partielle via PATCH, en transmettant uniquement la nouvelle adresse IP et en conservant les autres propriétés de l'enregistrement.
- Validation de l'adresse IP publique et vérification de l'identifiant, du nom et du type de l'enregistrement avant toute écriture.
- Services de secours pour la détection de l'adresse IP et mise en cache par famille d'adresses IP pendant chaque exécution.
- Délais d'attente HTTP configurables, gestion des erreurs et poursuite du traitement des autres sections en cas d'échec opérationnel.
- Mode simulation (dry-run), sélection des sections, journalisation et codes de sortie.
- Exécution sous Linux, Windows et macOS, sans Docker ni service fonctionnant en permanence.

### Fonctionnement

1. Le script lit le fichier de configuration.
2. Il détecte et valide l'adresse publique de la famille IP correspondante.
3. Il interroge l'API Cloudflare pour retrouver l'enregistrement DNS par son identifiant ou par son nom et son type. Si l'enregistrement n'existe pas, il peut le créer lorsque l'option `--create-record` est activée.
4. Il compare les adresses. Si elles sont identiques, il laisse l'enregistrement inchangé.
5. Si elles diffèrent, il envoie uniquement le champ `content` via PATCH et vérifie la réponse.
6. Il consigne le résultat dans les journaux et passe à la section suivante.

Chaque exécution se termine une fois les sections sélectionnées traitées. Pour effectuer des mises à jour périodiques, utilisez le planificateur de tâches de votre système d'exploitation.

## Prérequis

- Python 3.10 ou ultérieur (les versions 3.10 et 3.13 figurent dans la matrice de tests du projet).
- Bibliothèque Python `requests`.
- Connectivité HTTPS vers l'API Cloudflare et les services de détection d'adresse IP publique.
- Une zone DNS gérée par Cloudflare. Les enregistrements A et AAAA peuvent être créés par le script avec `--create-record`.
- Un accès autorisé à l'API Cloudflare.

## Installation

Clonez le dépôt :

~~~bash
git clone https://github.com/rmbinformatica/cloudflare-ddns.git
cd cloudflare-ddns
~~~

### Linux et macOS

Il est recommandé d'utiliser un environnement virtuel :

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

Dans les exemples suivants, la commande `python` suppose que l'environnement virtuel est actif ou que l'interpréteur approprié figure dans le PATH. Sous Windows, si vous préférez ne pas activer l'environnement virtuel, remplacez `python` par `.\.venv\Scripts\python.exe`.

## Préparation dans Cloudflare

### 1. Créer ou identifier l'enregistrement DNS

1. Connectez-vous au [tableau de bord Cloudflare](https://dash.cloudflare.com/).
2. Sélectionnez le compte et le domaine à mettre à jour.
3. Accédez à **DNS > Records** (Enregistrements).
4. Si l'enregistrement n'existe pas, sélectionnez **Add record** et configurez les champs suivants :
   - **Type :** A pour IPv4 ou AAAA pour IPv6.
   - **Name :** le sous-domaine souhaité (par exemple `vpn`) ou `@` pour le domaine racine.
   - **IP address :** l'adresse IP actuelle du service.
   - **Proxy status :** choisissez le réglage adapté à votre application. Pour un accès direct par VPN ou SSH, utilisez généralement **DNS only**.
   - **TTL :** choisissez une valeur adaptée à vos besoins.
5. Enregistrez les modifications.

Vous pouvez ignorer la création manuelle et utiliser `--create-record`, comme indiqué dans les exemples ci-dessous. Pour une configuration double pile (dual-stack), configurez un enregistrement A et un enregistrement AAAA, même si les deux portent le même nom. Le script ne supprime pas d'enregistrements.

### 2. Obtenir le Zone ID

1. Dans le tableau de bord, ouvrez le domaine que vous souhaitez gérer.
2. Accédez à **Overview** (Vue d'ensemble).
3. Repérez le champ **Zone ID**, généralement dans la section des informations relatives à l'API, puis copiez sa valeur.

Ne confondez pas le Zone ID avec l'Account ID. Chaque zone possède son propre identifiant.

Référence : [Trouver les identifiants de compte et de zone](https://developers.cloudflare.com/fundamentals/account/find-account-and-zone-ids/).

### 3. Créer un jeton API à portée limitée (recommandé)

Un jeton API à portée limitée (Scoped API Token) restreint les autorisations et les zones accessibles avec cet identifiant. Contrairement à la Global API Key, il ne nécessite pas d'accès à l'ensemble des ressources de l'utilisateur.

1. Accédez à [My Profile > API Tokens](https://dash.cloudflare.com/profile/api-tokens).
2. Cliquez sur **Create Token**.
3. Sélectionnez le modèle **Edit zone DNS** ou créez un jeton personnalisé.
4. Attribuez-lui un nom explicite, par exemple Cloudflare DDNS - example.com.
5. Dans **Permissions**, vérifiez l'autorisation suivante :

   | Catégorie | Ressource | Autorisation |
   | --- | --- | --- |
   | Zone | DNS | Edit |

   L'autorisation DNS Edit (appelée DNS Write dans la documentation de l'API) permet de consulter et de modifier les enregistrements DNS. Le script ne nécessite pas d'autres autorisations administratives, car le Zone ID est fourni dans la configuration.

6. Dans **Zone Resources**, limitez l'accès :

   | Règle | Portée | Domaine |
   | --- | --- | --- |
   | Include | Specific zone | example.com |

   Si vous disposez de plusieurs comptes, sélectionnez le compte et la zone appropriés. Privilégiez des jetons distincts pour chaque client. Évitez d'autoriser toutes les zones sans nécessité.

7. Si la machine possède une adresse IP publique dynamique, ne limitez pas le jeton à son IP publique actuelle dans **Client IP Address Filtering** : un changement d'adresse pourrait empêcher l'authentification du script. N'utilisez cette restriction que si vous disposez d'une adresse IP de sortie stable et appropriée.
8. Si vous le souhaitez, définissez la durée de validité du jeton et prévoyez son renouvellement avant expiration.
9. Accédez au récapitulatif, vérifiez les autorisations et la portée, puis confirmez avec **Create Token**.
10. Copiez la valeur secrète du jeton et conservez-la en lieu sûr. Cloudflare ne réaffichera pas le secret d'origine après cette étape.

> [!IMPORTANT]
> L'autorisation DNS Edit s'applique aux enregistrements DNS de toute la zone autorisée, et non uniquement à l'hôte configuré dans le script. Utilisez la portée la plus restreinte possible et ne publiez jamais le jeton dans un dépôt.

Référence officielle : [Create API token](https://developers.cloudflare.com/fundamentals/api/get-started/create-token/).

### 4. Obtenir le Record ID

Le Record ID identifie un enregistrement DNS précis au sein de la zone. Les enregistrements A et AAAA ont des identifiants distincts, même s'ils partagent le même nom.

Ce champ est facultatif : laissez `record_id` vide pour que le script recherche l'enregistrement par son nom et son type. Si plusieurs enregistrements partagent le même nom et le même type, indiquez l'identifiant exact. Pour effectuer une recherche manuelle, utilisez l'utilitaire interactif ci-dessous, qui demande le jeton sans l'afficher à l'écran.

Exécutez `get-record-id.py` :

~~~bash
python get-record-id.py
~~~

Renseignez les informations demandées : Zone ID, nom DNS complet, type d'enregistrement (A ou AAAA) et jeton API. L'utilitaire affiche actuellement ses invites et ses résultats en portugais. Exemple de sortie (valeurs fictives) :

~~~text
Record ID: 00000000000000000000000000000001
Tipo: A | Nome: vpn.example.com | IP: 192.0.2.10
~~~

Si vous le souhaitez, copiez le Record ID affiché dans le fichier INI. Si plusieurs résultats sont renvoyés, identifiez le bon enregistrement en vérifiant également son adresse IP actuelle. Si aucun résultat n'est renvoyé, vérifiez le nom DNS complet, le type, la zone et l'existence de l'enregistrement.

Référence officielle : [List DNS Records](https://developers.cloudflare.com/api/resources/dns/subresources/records/methods/list/).

## Configuration

Copiez [config.example.ini](config.example.ini) vers `config.ini` et adaptez les valeurs à votre installation. Enregistrez le fichier en UTF-8.

Chaque section du fichier INI représente un enregistrement DNS. Les identifiants des exemples sont fictifs : remplacez-les par les identifiants réels, composés de 32 caractères hexadécimaux.

### Champs de configuration

| Champ | Description |
| --- | --- |
| `zone_id` | Identifiant de la zone Cloudflare. Obligatoire. |
| `record_id` | Identifiant de l'enregistrement DNS. Facultatif ; s'il est absent ou vide, la recherche s'effectue par nom et type. |
| `host_record` | Nom DNS complet, par exemple vpn.example.com. Obligatoire. |
| `record_type` | A ou AAAA. Facultatif si le nom de la section se termine par ipv4 ou ipv6. |
| `api_token` | Jeton API renseigné directement dans le fichier INI. |
| `api_token_env` | Nom de la variable d'environnement contenant le jeton API. |
| `x_auth_email` | Adresse électronique du compte (ancienne méthode d'authentification). |
| `x_auth_key` | Global API Key (ancienne méthode d'authentification). |
| `x_auth_email_env` | Nom de la variable d'environnement contenant l'adresse électronique du compte. |
| `x_auth_key_env` | Nom de la variable d'environnement contenant la Global API Key. |

**Choisissez une seule manière de fournir votre jeton :** utilisez `api_token = YOUR_API_TOKEN` pour coller le jeton lui-même dans votre fichier INI local, ou `api_token_env = CLOUDFLARE_API_TOKEN` pour indiquer le nom d'une variable d'environnement préalablement définie. Commentez ou supprimez l'autre option ; ne les utilisez pas simultanément. La même règle s'applique à chaque paire de champs de l'ancienne méthode d'authentification. Le jeton API est prioritaire sur les anciens identifiants ; supprimez les anciens champs après la migration.

En l'absence de `record_type`, la famille IP est déduite du suffixe ipv4 ou ipv6 du nom de la section. Lorsqu'il est renseigné, `record_type` est prioritaire.

### Exemple 1 — IPv4 avec un jeton API dans le fichier INI

~~~ini
[vpn_ipv4]
zone_id = 00000000000000000000000000000001
record_id = 00000000000000000000000000000002
host_record = vpn.example.com
api_token = YOUR_API_TOKEN
~~~

C'est l'option la plus simple pour un fichier de configuration local à accès restreint. N'insérez jamais de jeton réel dans le fichier d'exemple public.

### Exemple 2 — IPv6 avec une variable d'environnement

~~~ini
[server_ipv6]
zone_id = 00000000000000000000000000000001
record_id = 00000000000000000000000000000003
host_record = server.example.com
api_token_env = CLOUDFLARE_API_TOKEN
~~~

Dans le fichier INI, indiquez le nom de la variable, et non sa valeur. Avant d'exécuter le script, rendez la variable disponible dans l'environnement du processus.

**Linux et macOS (Bash) :**

~~~bash
read -r -s -p "API Token: " CLOUDFLARE_API_TOKEN
echo
export CLOUDFLARE_API_TOKEN
python cloudflare_ddns.py --dry-run
~~~

**Windows (PowerShell) :**

~~~powershell
$secret = Read-Host "API Token" -AsSecureString
$env:CLOUDFLARE_API_TOKEN = [System.Net.NetworkCredential]::new("", $secret).Password
python cloudflare_ddns.py --dry-run
~~~

Ces variables sont définies dans la session en cours et héritées par les processus lancés depuis celle-ci. Pour une tâche planifiée, configurez-les dans l'environnement propre à cette tâche ou utilisez un fichier INI protégé. Le script ne charge pas automatiquement les fichiers `.env`.

Pour supprimer la variable une fois le travail terminé, utilisez `unset CLOUDFLARE_API_TOKEN` sous Bash ou `Remove-Item Env:CLOUDFLARE_API_TOKEN` sous PowerShell.

### Exemple 3 — Double pile (IPv4 et IPv6)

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

Chaque enregistrement possède son propre Record ID. Le jeton peut être partagé entre les enregistrements de la même zone autorisée.

### Exemple 4 — Plusieurs domaines et comptes

~~~ini
[client-a]
record_type = A
zone_id = 00000000000000000000000000000001
record_id = 00000000000000000000000000000002
host_record = vpn.example.com
api_token_env = TOKEN_CLIENT_A

[client-b]
record_type = A
zone_id = 00000000000000000000000000000004
record_id = 00000000000000000000000000000005
host_record = access.example.net
api_token_env = TOKEN_CLIENT_B
~~~

Chaque section possède ses propres identifiants d'authentification et peut cibler un compte ou une zone différente. Le nom de la section peut être choisi librement lorsque `record_type` est renseigné.

**Attention :** tous les enregistrements d'une même famille IP reçoivent l'adresse publique détectée depuis la machine qui exécute le script. Pour mettre à jour plusieurs sites physiques disposant de connexions publiques différentes, exécutez le script sur chaque site avec sa configuration respective.

### Exemple 5 — Compatibilité avec la Global API Key

~~~ini
[ipv4]
zone_id = 00000000000000000000000000000001
record_id = 00000000000000000000000000000002
host_record = vpn.example.com
x_auth_email = user@example.com
x_auth_key = YOUR_GLOBAL_API_KEY
~~~

L'ancienne méthode d'authentification reste prise en charge. Le script consigne un avertissement recommandant l'utilisation d'un jeton API à portée limitée.

### Exemple 6 — Rechercher ou créer automatiquement un enregistrement DNS

~~~ini
[new_ipv4]
zone_id = 00000000000000000000000000000001
record_id =
host_record = new.example.com
api_token = YOUR_API_TOKEN
~~~

Lorsque `record_id` est vide, le script recherche dans la zone indiquée le nom DNS complet et le type exacts. S'il trouve un seul enregistrement correspondant, il le met à jour normalement. S'il en trouve plusieurs, il exige un Record ID explicite afin d'éviter de modifier le mauvais enregistrement.

Pour simuler la création :

~~~bash
python cloudflare_ddns.py -s new_ipv4 --create-record --dry-run
~~~

Pour créer l'enregistrement s'il n'existe pas (ou le mettre à jour s'il existe déjà) :

~~~bash
python cloudflare_ddns.py -s new_ipv4 --create-record
~~~

Les nouveaux enregistrements utilisent l'adresse IP publique détectée, un TTL automatique et le mode **DNS only** (proxy désactivé). Si nécessaire, modifiez ensuite les paramètres de proxy et de TTL dans le tableau de bord ; les mises à jour ultérieures conserveront ces propriétés. Le script consigne l'identifiant trouvé ou créé dans les journaux et ne modifie pas le fichier INI. Vous pouvez laisser l'identifiant vide pour rechercher l'enregistrement à chaque exécution.

Si un identifiant explicitement renseigné n'existe plus, `--create-record` permet de relancer une recherche par nom et type après une réponse indiquant que l'enregistrement est introuvable. Corrigez l'identifiant dans le fichier INI ou laissez-le vide pour les prochaines exécutions. Les erreurs d'authentification, d'autorisation ou de réseau ne sont pas assimilées à une absence d'enregistrement. Aucun enregistrement n'est créé sans cette option.

### Migration depuis le script d'origine

Si vous utilisiez auparavant `atualiza-ip-cloudflare.py` du [dépôt d'origine](https://github.com/renatomb/scripts_python) :

1. Installez la version actuelle en suivant les instructions de ce README.
2. Copiez votre fichier `cfg_atualiza-ip.ini` existant vers `config.ini`, ou sélectionnez-le via `--config`.
3. Exécutez d'abord le script avec `--dry-run`.
4. Vérifiez les résultats et, s'ils sont corrects, mettez à jour la commande de votre tâche planifiée.
5. Dès que possible, remplacez la Global API Key par un jeton API à portée limitée.

Il n'est pas nécessaire de modifier les noms des sections ou les champs existants pour migrer une ancienne configuration valide.

## Utilisation et options de ligne de commande

Par défaut, le fichier `config.ini` est recherché dans le répertoire de travail courant, qui n'est pas nécessairement le répertoire du script.

Commencez par tester votre configuration sans modifier le DNS :

~~~bash
python cloudflare_ddns.py --dry-run -v
~~~

Lorsque vous êtes prêt, exécutez le script normalement :

~~~bash
python cloudflare_ddns.py
~~~

### Options disponibles

| Option | Description |
| --- | --- |
| `-h, --help` | Affiche l'aide de la ligne de commande. |
| `--version` | Affiche la version du script. |
| `-c, --config FILE` | Sélectionne le fichier INI. Valeur par défaut : config.ini. |
| `-s, --section SECTION` | Traite uniquement la section indiquée. Peut être répétée pour sélectionner plusieurs sections. |
| `--timeout SECONDS` | Délai d'attente positif de connexion/lecture par requête HTTP. Valeur par défaut : 10 secondes. |
| `--dry-run` | Interroge les services de détection et l'API sans modifier le DNS. |
| `--create-record` | Crée un enregistrement manquant après une recherche par nom et type. Peut être combinée avec --dry-run. |
| `--log-file FILE` | Ajoute les journaux à un fichier, en plus de la sortie d'erreur standard (stderr). |
| `-v, --verbose` | Active les messages de diagnostic détaillés. |

### Exemples

Afficher la version et l'aide :

~~~bash
python cloudflare_ddns.py --version
python cloudflare_ddns.py --help
~~~

Utiliser un autre fichier de configuration :

~~~bash
python cloudflare_ddns.py --config client01.ini
~~~

Sélectionner un seul enregistrement :

~~~bash
python cloudflare_ddns.py --section server_ipv4
~~~

Sélectionner deux sections :

~~~bash
python cloudflare_ddns.py -s server_ipv4 -s server_ipv6
~~~

Simuler une mise à jour avec un délai d'attente plus long :

~~~bash
python cloudflare_ddns.py -c config.ini --timeout 20 --dry-run -v
~~~

Enregistrer les journaux dans un fichier :

~~~bash
python cloudflare_ddns.py --log-file ddns.log
~~~

Combiner plusieurs options :

~~~bash
python cloudflare_ddns.py -c client01.ini -s vpn_ipv4 --timeout 15 --log-file client01.log
~~~

Le mode dry-run nécessite une connexion réseau et des identifiants valides. Il indique ce qui serait mis à jour ou, avec `--create-record`, créé, mais ne teste pas les autorisations d'écriture effectives et n'envoie aucune requête PATCH ou POST.

### Journaux

Exemples à titre indicatif :

~~~text
2026-11-28 12:00:00 INFO [vpn_ipv4] vpn.example.com unchanged (198.51.100.10)
2026-11-28 12:05:00 INFO [vpn_ipv4] vpn.example.com updated: 198.51.100.10 -> 198.51.100.20
2026-11-28 12:05:00 INFO Completed: 1 successful, 0 failed
~~~

Le script principal affiche ses messages en anglais. Les journaux opérationnels ne contiennent ni le jeton API, ni la Global API Key, ni le contenu brut des réponses HTTP. Ils peuvent toutefois contenir les noms d'hôtes et les adresses IP.

### Codes de sortie

| Code | Signification |
| --- | --- |
| 0 | Toutes les sections sélectionnées ont été traitées avec succès, y compris les enregistrements inchangés et les simulations réussies. |
| 1 | Au moins une section a rencontré une erreur opérationnelle. Les autres sections sont néanmoins traitées. |
| 2 | Erreur de configuration globale ou d'initialisation, fichier journal inaccessible ou arguments invalides. |

Sous Bash, consultez le code de sortie immédiatement après l'exécution du script avec `echo $?`. Sous PowerShell, utilisez `$LASTEXITCODE`.

## Planification automatique

Cloudflare DDNS effectue un cycle de mise à jour à chaque invocation. Utilisez cron ou le Planificateur de tâches Windows pour l'exécuter périodiquement.

### Linux (cron)

En supposant une installation dans `/opt/cloudflare-ddns`, un environnement virtuel dans `.venv` et un fichier INI local protégé :

~~~bash
crontab -e
~~~

Exemple d'exécution toutes les cinq minutes :

~~~cron
*/5 * * * * /opt/cloudflare-ddns/.venv/bin/python /opt/cloudflare-ddns/cloudflare_ddns.py --config /opt/cloudflare-ddns/config.ini --log-file /opt/cloudflare-ddns/ddns.log
~~~

Adaptez les chemins et utilisez un compte sans privilèges d'administration, disposant d'un accès en lecture à la configuration et en écriture au fichier journal. Si vous utilisez des variables d'environnement, rendez-les accessibles de manière sécurisée au processus lancé par cron, qui n'hérite pas automatiquement de votre session interactive.

Utilisez notre [Générateur de crontab en ligne](https://rmbinformatica.com.br/crontab/) pour créer d'autres planifications.

### Windows (Planificateur de tâches)

1. Ouvrez le **Planificateur de tâches** (taskschd.msc).
2. Sélectionnez **Créer une tâche** et attribuez-lui un nom, par exemple Cloudflare DDNS.
3. Dans l'onglet **Déclencheurs**, créez un déclencheur quotidien qui se répète toutes les cinq minutes, indéfiniment.
4. Dans l'onglet **Actions**, ajoutez une action de type **Démarrer un programme**.
5. Configurez les champs suivants, en adaptant les chemins :

   | Champ | Exemple |
   | --- | --- |
   | Programme/script | C:\cloudflare-ddns\.venv\Scripts\python.exe |
   | Ajouter des arguments | "C:\cloudflare-ddns\cloudflare_ddns.py" --config "C:\cloudflare-ddns\config.ini" --log-file "C:\cloudflare-ddns\ddns.log" |
   | Commencer dans | C:\cloudflare-ddns |

6. Configurez la tâche pour qu'elle ne lance pas de nouvelle instance si la précédente est toujours en cours d'exécution.
7. Utilisez un compte disposant des autorisations nécessaires sur les fichiers, sans demander d'élévation de privilèges.
8. Enregistrez la tâche, lancez-la manuellement depuis le Planificateur de tâches et vérifiez le résultat et les journaux.

Si vous utilisez `api_token_env`, assurez-vous que le compte et l'environnement de la tâche ont accès à la variable. Un jeton défini dans une session PowerShell interactive ne sera pas automatiquement accessible à la tâche planifiée.

### macOS

Vous pouvez utiliser launchd ou cron. Indiquez les chemins absolus de l'interpréteur Python, du script, du fichier INI et du fichier journal, en suivant les mêmes principes que dans les exemples précédents.

## Sécurité et limites

- Privilégiez les jetons API restreints à la zone nécessaire et évitez la Global API Key pour les nouvelles installations.
- Ne publiez jamais d'identifiants d'authentification, y compris ceux contenus dans des fichiers INI personnalisés. Le fichier `.gitignore` exclut `config.ini`, `cfg_atualiza-ip.ini` et `.env`, mais n'exclut pas automatiquement tous les fichiers INI portant un autre nom ni les fichiers déjà suivis par Git.
- Sous Linux/macOS, restreignez l'accès au fichier de configuration avec `chmod 600 config.ini`. Sous Windows, limitez les autorisations NTFS au compte exécutant le script et aux administrateurs autorisés.
- Si un identifiant secret est exposé, révoquez-le immédiatement et générez-en un nouveau. Supprimer un fichier ou un commit n'invalide pas le secret.
- Le script détecte l'IP publique via des services externes : ipify, ipinfo.io et SeeIP, selon la famille IP. Ces services reçoivent l'adresse IP source de la requête, mais pas les identifiants Cloudflare.
- La détection utilise la route réseau de sortie du processus. Les VPN, proxy, connexions multiples ou le CGNAT peuvent entraîner la détection d'une adresse différente de celle attendue.
- Le DDNS ne fournit pas d'adresse IP publique dédiée, ne contourne pas le CGNAT, n'ouvre pas de ports, ne modifie pas les règles du pare-feu et ne crée pas de connectivité IPv6.
- L'adresse IPv6 détectée est l'adresse publique utilisée par la machine pour se connecter au service externe. Vérifiez qu'elle correspond bien à celle destinée à recevoir les connexions entrantes, notamment lorsque des adresses temporaires de confidentialité sont utilisées.
- Pour les enregistrements avec proxy activé, les requêtes DNS publiques peuvent renvoyer les adresses IP de Cloudflare plutôt que l'IP d'origine. Le script interroge l'API et ne se limite pas à la résolution DNS publique.
- Le script ne gère pas automatiquement le basculement entre fournisseurs d'accès Internet et ne permet pas de sélectionner une interface réseau de sortie par section.
- Les journaux sur disque sont cumulatifs ; configurez une rotation externe des fichiers journaux en cas d'exécution régulière.

## Dépannage

| Symptôme | Points à vérifier |
| --- | --- |
| Could not read configuration file | Vérifiez le chemin du fichier INI, son encodage UTF-8 et les droits de lecture. |
| Missing configuration option | Vérifiez les champs obligatoires de la section. |
| Environment variable ... is missing or empty | Définissez la variable dans l'environnement du processus qui exécute le script. |
| HTTP status 401 ou 403 | Vérifiez les identifiants, leur validité, la portée de la zone, les autorisations DNS et les éventuelles restrictions d'IP source. |
| HTTP status 404 | Vérifiez les identifiants de la zone et de l'enregistrement. |
| DNS record not found | Vérifiez le nom et le type, ou utilisez --create-record pour créer l'enregistrement. |
| Multiple matching DNS records | Exécutez get-record-id.py et indiquez le Record ID exact dans le fichier INI. |
| Acesso negado (accès refusé dans get-record-id.py) | Vérifiez la validité, la portée et les autorisations DNS Read/Edit du jeton ; l'utilitaire indique le statut HTTP et les éventuels codes d'erreur Cloudflare. |
| HTTP status 429 | Réduisez la fréquence d'exécution et vérifiez les limites de l'API. |
| Could not discover a valid public IPv4/IPv6 address | Vérifiez la connectivité de la famille IP concernée, les règles du pare-feu et l'accès aux services externes. |
| Cloudflare record ... does not match configuration | Vérifiez l'identifiant, le nom DNS complet et le type de l'enregistrement. |
| unchanged | L'adresse enregistrée correspond déjà à l'IP publique. Ce n'est pas une erreur. |
| would change | Le mode simulation a détecté un changement sans modifier l'enregistrement. |

Pour établir un diagnostic, exécutez :

~~~bash
python cloudflare_ddns.py --dry-run --verbose
~~~

## Tests

Les tests unitaires utilisent le module `unittest` de la bibliothèque standard de Python et simulent les requêtes HTTP. Ils ne nécessitent pas de jetons réels et ne modifient pas les enregistrements DNS.

Depuis la racine du dépôt, après installation des dépendances :

~~~bash
python -m unittest discover -s tests -v
~~~

Le workflow [GitHub Actions](https://github.com/rmbinformatica/cloudflare-ddns/actions) est configuré pour exécuter la suite de tests sous Linux, Windows et macOS.

## Contributions et licence

Les suggestions, corrections et contributions sont les bienvenues. Ouvrez une [issue](https://github.com/rmbinformatica/cloudflare-ddns/issues) ou soumettez une pull request. Lorsque vous signalez un problème, retirez de vos exemples les identifiants d'authentification, adresses et autres données sensibles.

Le projet est distribué sous [licence MIT](LICENSE).

**Auteur :** [Renato Monteiro Batista](https://github.com/renatomb)  
**Maintenance :** [RMB Informática](https://rmbinformatica.com)  
**Dépôt officiel :** [rmbinformatica/cloudflare-ddns](https://github.com/rmbinformatica/cloudflare-ddns)

Ce projet est indépendant et n'est pas officiellement affilié à Cloudflare.
