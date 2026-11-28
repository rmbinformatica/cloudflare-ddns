# Cloudflare DDNS

[Português (Brasil)](README.md) | [English](README.en.md) | [Italiano](README.it.md) | [Français](README.fr.md) | [Deutsch](README.de.md) | **Español**

![Versión](https://img.shields.io/badge/versi%C3%B3n-1.2.0-blue)
[![Licencia MIT](https://img.shields.io/badge/licencia-MIT-green)](LICENSE)
[![Tests](https://github.com/rmbinformatica/cloudflare-ddns/actions/workflows/tests.yml/badge.svg)](https://github.com/rmbinformatica/cloudflare-ddns/actions/workflows/tests.yml)

Una herramienta ligera de actualización de DNS dinámico (DDNS) para Cloudflare, desarrollada en Python para administradores de sistemas, proveedores de servicios gestionados (MSP), servidores locales y entornos autohospedados.

Mantenga sus registros DNS sincronizados con la dirección IP pública de su conexión a Internet, incluso cuando su proveedor de Internet la cambie. Un único script puede actualizar registros IPv4 e IPv6 de distintos dominios, zonas DNS y cuentas de Cloudflare.

Desarrollado por [Renato Monteiro Batista](https://github.com/renatomb) y mantenido por [RMB Informática](https://rmbinformatica.com).

## Índice

- [Características](#características)
- [Requisitos](#requisitos)
- [Instalación](#instalación)
- [Preparación en Cloudflare](#preparación-en-cloudflare)
- [Configuración](#configuración)
- [Uso y opciones de línea de comandos](#uso-y-opciones-de-línea-de-comandos)
- [Programación automática](#programación-automática)
- [Seguridad y limitaciones](#seguridad-y-limitaciones)
- [Solución de problemas](#solución-de-problemas)
- [Pruebas](#pruebas)
- [Contribuciones y licencia](#contribuciones-y-licencia)

## Características

- Compatibilidad con registros DNS de tipo A (IPv4) y AAAA (IPv6).
- Gestión de múltiples registros, zonas, dominios y cuentas en un único archivo de configuración INI.
- Autenticación mediante tokens de API con alcance restringido (Scoped API Token) y compatibilidad con la clave global de API (Global API Key).
- Credenciales independientes por sección, proporcionadas directamente en el archivo INI o mediante variables de entorno.
- Búsqueda automática del identificador del registro por nombre y tipo cuando no se especifica, con creación opcional mediante `--create-record`.
- Consulta del registro DNS existente antes de actualizarlo: si la dirección IP no ha cambiado, no se realiza ninguna escritura.
- Actualización parcial mediante PATCH, enviando únicamente la nueva dirección IP y conservando las demás propiedades del registro.
- Validación de la IP pública y verificación del identificador, nombre y tipo del registro antes de escribir.
- Servicios alternativos de detección de IP y almacenamiento temporal en caché por familia de IP durante cada ejecución.
- Tiempos de espera HTTP configurables, gestión de errores y continuación del procesamiento de las demás secciones en caso de error operativo.
- Modo de simulación (dry-run), selección de secciones, registros de actividad y códigos de salida.
- Ejecución en Linux, Windows y macOS sin Docker ni servicios en funcionamiento permanente.

### Cómo funciona

1. El script lee el archivo de configuración.
2. Detecta y valida la dirección pública de la familia IP correspondiente.
3. Consulta el registro DNS mediante la API de Cloudflare, por su identificador o por su nombre y tipo. Si el registro no existe, puede crearlo cuando se activa `--create-record`.
4. Compara las direcciones. Si son idénticas, deja el registro sin cambios.
5. Si son distintas, envía únicamente el campo `content` mediante PATCH y verifica la respuesta.
6. Registra el resultado y procesa la siguiente sección.

Cada ejecución finaliza tras procesar las secciones seleccionadas. Utilice el programador de tareas de su sistema operativo para realizar actualizaciones periódicas.

## Requisitos

- Python 3.10 o posterior (las versiones 3.10 y 3.13 están incluidas en la matriz de pruebas del proyecto).
- La biblioteca de Python `requests`.
- Conectividad HTTPS con la API de Cloudflare y los servicios de detección de IP pública.
- Una zona DNS administrada por Cloudflare. El script puede crear registros A y AAAA mediante `--create-record`.
- Acceso autorizado a la API de Cloudflare.

## Instalación

Clone el repositorio:

~~~bash
git clone https://github.com/rmbinformatica/cloudflare-ddns.git
cd cloudflare-ddns
~~~

### Linux y macOS

Se recomienda utilizar un entorno virtual:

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

Los siguientes ejemplos presuponen que el entorno virtual está activo o que el intérprete de Python adecuado está disponible en el PATH. En Windows, si prefiere no activar el entorno virtual, sustituya `python` por `.\.venv\Scripts\python.exe`.

## Preparación en Cloudflare

### 1. Crear o identificar el registro DNS

1. Inicie sesión en el [panel de control de Cloudflare](https://dash.cloudflare.com/).
2. Seleccione la cuenta y el dominio que desea actualizar.
3. Acceda a **DNS > Records** (Registros).
4. Si el registro no existe, seleccione **Add record** y configure los siguientes campos:
   - **Type:** A para IPv4 o AAAA para IPv6.
   - **Name:** el subdominio deseado (por ejemplo, `vpn`) o `@` para el dominio raíz.
   - **IP address:** la dirección IP actual del servicio.
   - **Proxy status:** seleccione el ajuste apropiado para su aplicación. Para acceder directamente mediante VPN o SSH, utilice normalmente **DNS only**.
   - **TTL:** elija un valor adecuado para sus necesidades.
5. Guarde el registro.

Puede omitir la creación manual y utilizar `--create-record`, como se muestra en los ejemplos siguientes. Para configuraciones de doble pila (dual-stack), configure un registro A y otro AAAA, incluso si ambos utilizan el mismo nombre. El script no elimina registros.

### 2. Obtener el Zone ID

1. Abra en el panel de control el dominio que desea administrar.
2. Acceda a **Overview** (Información general).
3. Localice el campo **Zone ID**, normalmente en el área de información de la API, y copie su valor.

No confunda el Zone ID con el Account ID. Cada zona tiene su propio identificador.

Referencia: [Cómo encontrar los identificadores de cuenta y zona](https://developers.cloudflare.com/fundamentals/account/find-account-and-zone-ids/).

### 3. Crear un token de API con alcance restringido (recomendado)

Un token de API con alcance restringido (Scoped API Token) limita los permisos y las zonas a las que puede acceder la credencial. A diferencia de la Global API Key, no requiere acceso a todos los recursos del usuario.

1. Acceda a [My Profile > API Tokens](https://dash.cloudflare.com/profile/api-tokens).
2. Haga clic en **Create Token**.
3. Seleccione la plantilla **Edit zone DNS** o cree un token personalizado.
4. Asigne un nombre descriptivo, por ejemplo Cloudflare DDNS - example.com.
5. En **Permissions**, verifique el siguiente permiso:

   | Categoría | Recurso | Permiso |
   | --- | --- | --- |
   | Zone | DNS | Edit |

   El permiso DNS Edit (denominado DNS Write en la documentación de la API) permite consultar y modificar registros DNS. El script no requiere permisos administrativos adicionales, ya que el Zone ID se proporciona en la configuración.

6. En **Zone Resources**, restrinja el acceso:

   | Regla | Alcance | Dominio |
   | --- | --- | --- |
   | Include | Specific zone | example.com |

   Si dispone de varias cuentas, seleccione la cuenta y la zona correctas. Utilice preferentemente tokens independientes para distintos clientes. Evite conceder acceso a todas las zonas si no es necesario.

7. Si el equipo tiene una dirección IP pública dinámica, no restrinja el token a su IP pública actual en **Client IP Address Filtering**. Un cambio de IP podría impedir que el script se autentique. Utilice esta restricción únicamente si dispone de una dirección IP de salida estable y adecuada.
8. Opcionalmente, configure el periodo de validez del token y planifique su renovación antes de que caduque.
9. Acceda al resumen, revise los permisos y el alcance y confirme con **Create Token**.
10. Copie el valor secreto del token y guárdelo de forma segura. Cloudflare no volverá a mostrar el secreto original después de este paso.

> [!IMPORTANT]
> El permiso DNS Edit se aplica a los registros DNS de toda la zona autorizada, no únicamente al host configurado en el script. Utilice el alcance más restringido posible y nunca publique el token en un repositorio.

Referencia oficial: [Create API token](https://developers.cloudflare.com/fundamentals/api/get-started/create-token/).

### 4. Obtener el Record ID

El Record ID identifica un registro DNS específico dentro de una zona. Los registros A y AAAA tienen identificadores diferentes, incluso cuando comparten el mismo nombre.

Este campo es opcional: deje `record_id` vacío para que el script localice el registro por su nombre y tipo. Si varios registros comparten el mismo nombre y tipo, proporcione el identificador exacto. Para buscarlo manualmente, utilice la siguiente herramienta interactiva, que solicita el token sin mostrarlo en pantalla.

Ejecute `get-record-id.py`:

~~~bash
python get-record-id.py
~~~

Introduzca los datos solicitados: Zone ID, nombre DNS completo, tipo de registro (A o AAAA) y token de API. Actualmente, la herramienta muestra sus solicitudes de datos y resultados en portugués. Ejemplo de salida (valores ficticios):

~~~text
Record ID: 00000000000000000000000000000001
Tipo: A | Nome: vpn.example.com | IP: 192.0.2.10
~~~

Si lo desea, copie el Record ID mostrado en el archivo INI. Si se devuelven varios registros, identifique el correcto comprobando su dirección IP actual. Si no se devuelve ningún resultado, compruebe el nombre DNS completo, el tipo, la zona y la existencia del registro.

Referencia oficial: [List DNS Records](https://developers.cloudflare.com/api/resources/dns/subresources/records/methods/list/).

## Configuración

Copie [config.example.ini](config.example.ini) como `config.ini` y adapte los valores a su instalación. Guarde el archivo con codificación UTF-8.

Cada sección del archivo INI representa un registro DNS. Los identificadores de los ejemplos son ficticios; sustitúyalos por los identificadores reales de 32 caracteres hexadecimales.

### Campos de configuración

| Campo | Descripción |
| --- | --- |
| `zone_id` | Identificador de la zona de Cloudflare. Obligatorio. |
| `record_id` | Identificador del registro DNS. Opcional; si se omite o se deja vacío, la búsqueda se realiza por nombre y tipo. |
| `host_record` | Nombre DNS completo, por ejemplo vpn.example.com. Obligatorio. |
| `record_type` | A o AAAA. Opcional si el nombre de la sección termina en ipv4 o ipv6. |
| `api_token` | Token de API proporcionado directamente en el archivo INI. |
| `api_token_env` | Nombre de la variable de entorno que contiene el token de API. |
| `x_auth_email` | Dirección de correo electrónico de la cuenta (método de autenticación anterior). |
| `x_auth_key` | Global API Key (método de autenticación anterior). |
| `x_auth_email_env` | Nombre de la variable de entorno que contiene la dirección de correo electrónico de la cuenta. |
| `x_auth_key_env` | Nombre de la variable de entorno que contiene la Global API Key. |

**Elija una sola forma de proporcionar el token:** utilice `api_token = YOUR_API_TOKEN` para pegar el token real en el archivo INI local, o `api_token_env = CLOUDFLARE_API_TOKEN` para indicar el nombre de una variable de entorno que haya definido previamente. Comente o elimine la otra opción; no utilice ambas simultáneamente. La misma regla se aplica a cada par de campos del método de autenticación anterior. Un token de API configurado tiene prioridad sobre las credenciales anteriores; elimine los campos antiguos después de migrar.

Si se omite `record_type`, la familia IP se deduce del sufijo ipv4 o ipv6 del nombre de la sección. Si se especifica, `record_type` tiene prioridad.

### Ejemplo 1 — IPv4 con un token de API en el archivo INI

~~~ini
[vpn_ipv4]
zone_id = 00000000000000000000000000000001
record_id = 00000000000000000000000000000002
host_record = vpn.example.com
api_token = YOUR_API_TOKEN
~~~

Esta es la opción más sencilla para un archivo de configuración local con acceso restringido. Nunca introduzca un token real en el archivo de ejemplo público.

### Ejemplo 2 — IPv6 con una variable de entorno

~~~ini
[server_ipv6]
zone_id = 00000000000000000000000000000001
record_id = 00000000000000000000000000000003
host_record = server.example.com
api_token_env = CLOUDFLARE_API_TOKEN
~~~

En el archivo INI, especifique el nombre de la variable, no su valor. Antes de ejecutar el script, asegúrese de que la variable esté disponible en el entorno del proceso.

**Linux y macOS (Bash):**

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

Estas variables se definen en la sesión actual y son heredadas por los procesos que se inician desde ella. Para una tarea programada, configúrelas en el entorno de la propia tarea o utilice un archivo INI protegido. El script no carga automáticamente archivos `.env`.

Para eliminar la variable al finalizar, utilice `unset CLOUDFLARE_API_TOKEN` en Bash o `Remove-Item Env:CLOUDFLARE_API_TOKEN` en PowerShell.

### Ejemplo 3 — Doble pila (IPv4 e IPv6)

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

Cada registro tiene su propio Record ID. El token puede compartirse entre registros de la misma zona autorizada.

### Ejemplo 4 — Múltiples dominios y cuentas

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

Cada sección dispone de credenciales independientes y puede apuntar a una cuenta o zona distinta. Los nombres de las secciones pueden elegirse libremente cuando se especifica `record_type`.

**Nota:** todos los registros de una misma familia IP reciben la dirección pública detectada desde el equipo que ejecuta el script. Para actualizar distintas ubicaciones físicas con conexiones públicas diferentes, ejecute el script en cada ubicación con su configuración correspondiente.

### Ejemplo 5 — Compatibilidad con la Global API Key

~~~ini
[ipv4]
zone_id = 00000000000000000000000000000001
record_id = 00000000000000000000000000000002
host_record = vpn.example.com
x_auth_email = user@example.com
x_auth_key = YOUR_GLOBAL_API_KEY
~~~

El método de autenticación anterior sigue siendo compatible. El script registra una advertencia en la que recomienda utilizar un token de API con alcance restringido.

### Ejemplo 6 — Buscar o crear automáticamente un registro DNS

~~~ini
[new_ipv4]
zone_id = 00000000000000000000000000000001
record_id =
host_record = new.example.com
api_token = YOUR_API_TOKEN
~~~

Con `record_id` vacío, el script busca en la zona especificada el nombre DNS completo y el tipo exactos. Si encuentra un único registro coincidente, lo actualiza normalmente. Si encuentra varios, requiere un Record ID explícito para evitar modificar el registro equivocado.

Para simular la creación del registro:

~~~bash
python cloudflare_ddns.py -s new_ipv4 --create-record --dry-run
~~~

Para crear el registro si no existe (o actualizarlo si ya existe):

~~~bash
python cloudflare_ddns.py -s new_ipv4 --create-record
~~~

Los nuevos registros utilizan la dirección IP pública detectada, TTL automático y el modo **DNS only** (proxy desactivado). Si es necesario, ajuste posteriormente la configuración del proxy y del TTL en el panel de control; las actualizaciones posteriores conservarán estas propiedades. El script registra el identificador encontrado o creado y no modifica el archivo INI. Puede dejar el identificador vacío para buscar el registro en cada ejecución.

Si un identificador configurado explícitamente ya no existe, `--create-record` permite volver a buscar por nombre y tipo tras recibir una respuesta que indica que el registro no se ha encontrado. Corrija el identificador en el archivo INI o déjelo vacío para las siguientes ejecuciones. Los errores de autenticación, permisos y red no se interpretan como registros inexistentes. No se crean registros sin esta opción.

### Migración desde el script original

Si anteriormente utilizaba `atualiza-ip-cloudflare.py` del [repositorio original](https://github.com/renatomb/scripts_python):

1. Instale la versión actual siguiendo las instrucciones de este README.
2. Copie su archivo `cfg_atualiza-ip.ini` existente como `config.ini`, o selecciónelo mediante `--config`.
3. Ejecute primero el script con `--dry-run`.
4. Revise los resultados y, si son correctos, actualice el comando de su tarea programada.
5. Sustituya la Global API Key por un token de API con alcance restringido siempre que sea posible.

No es necesario cambiar los nombres de las secciones ni los campos existentes para migrar una configuración anterior válida.

## Uso y opciones de línea de comandos

De forma predeterminada, el archivo `config.ini` se lee desde el directorio de trabajo actual, que no es necesariamente el directorio que contiene el script.

Primero, pruebe la configuración sin modificar el DNS:

~~~bash
python cloudflare_ddns.py --dry-run -v
~~~

Cuando esté listo, ejecute el script normalmente:

~~~bash
python cloudflare_ddns.py
~~~

### Opciones disponibles

| Opción | Descripción |
| --- | --- |
| `-h, --help` | Muestra la ayuda de la línea de comandos. |
| `--version` | Muestra la versión del script. |
| `-c, --config FILE` | Selecciona el archivo INI. Valor predeterminado: config.ini. |
| `-s, --section SECTION` | Procesa únicamente la sección especificada. Puede repetirse para seleccionar varias secciones. |
| `--timeout SECONDS` | Tiempo de espera positivo de conexión/lectura por solicitud HTTP. Valor predeterminado: 10 segundos. |
| `--dry-run` | Consulta los servicios de detección y la API sin modificar el DNS. |
| `--create-record` | Crea un registro inexistente tras una búsqueda por nombre y tipo. Puede combinarse con --dry-run. |
| `--log-file FILE` | Añade los registros de actividad a un archivo, además de enviarlos a la salida de error estándar (stderr). |
| `-v, --verbose` | Activa los mensajes de diagnóstico detallados. |

### Ejemplos

Mostrar la versión y la ayuda:

~~~bash
python cloudflare_ddns.py --version
python cloudflare_ddns.py --help
~~~

Utilizar un archivo de configuración diferente:

~~~bash
python cloudflare_ddns.py --config customer01.ini
~~~

Seleccionar un único registro:

~~~bash
python cloudflare_ddns.py --section server_ipv4
~~~

Seleccionar dos secciones:

~~~bash
python cloudflare_ddns.py -s server_ipv4 -s server_ipv6
~~~

Simular una actualización con un tiempo de espera mayor:

~~~bash
python cloudflare_ddns.py -c config.ini --timeout 20 --dry-run -v
~~~

Guardar los registros de actividad en un archivo:

~~~bash
python cloudflare_ddns.py --log-file ddns.log
~~~

Combinar opciones:

~~~bash
python cloudflare_ddns.py -c customer01.ini -s vpn_ipv4 --timeout 15 --log-file customer01.log
~~~

El modo dry-run requiere conectividad de red y credenciales válidas. Informa de lo que se actualizaría o, con `--create-record`, se crearía, pero no comprueba los permisos efectivos de escritura ni envía solicitudes PATCH o POST.

### Registros de actividad (logs)

Ejemplos ilustrativos:

~~~text
2026-11-28 12:00:00 INFO [vpn_ipv4] vpn.example.com unchanged (198.51.100.10)
2026-11-28 12:05:00 INFO [vpn_ipv4] vpn.example.com updated: 198.51.100.10 -> 198.51.100.20
2026-11-28 12:05:00 INFO Completed: 1 successful, 0 failed
~~~

El script principal emite mensajes en inglés. Los registros de actividad no incluyen el token de API, la Global API Key ni el contenido sin procesar de las respuestas HTTP. Sin embargo, pueden contener nombres de hosts y direcciones IP.

### Códigos de salida

| Código | Significado |
| --- | --- |
| 0 | Todas las secciones seleccionadas se procesaron correctamente, incluidos los registros sin cambios y las simulaciones satisfactorias. |
| 1 | Al menos una sección encontró un error operativo. Las demás secciones siguen procesándose. |
| 2 | Error de configuración global o inicialización, archivo de registro inaccesible o argumentos no válidos. |

En Bash, compruebe el código de salida inmediatamente después de ejecutar el script con `echo $?`. En PowerShell, utilice `$LASTEXITCODE`.

## Programación automática

Cloudflare DDNS realiza un ciclo de actualización por cada ejecución. Utilice cron o el Programador de tareas de Windows para ejecutarlo periódicamente.

### Linux (cron)

Suponiendo una instalación en `/opt/cloudflare-ddns`, un entorno virtual en `.venv` y un archivo INI local protegido:

~~~bash
crontab -e
~~~

Ejemplo: ejecutar cada cinco minutos.

~~~cron
*/5 * * * * /opt/cloudflare-ddns/.venv/bin/python /opt/cloudflare-ddns/cloudflare_ddns.py --config /opt/cloudflare-ddns/config.ini --log-file /opt/cloudflare-ddns/ddns.log
~~~

Adapte las rutas y utilice una cuenta sin privilegios administrativos, con acceso de lectura a la configuración y de escritura al archivo de registro. Si utiliza variables de entorno, póngalas a disposición del proceso iniciado por cron de forma segura; este no hereda automáticamente su sesión interactiva.

Utilice nuestro [Generador de crontab en línea](https://rmbinformatica.com.br/crontab/) para crear otras programaciones.

### Windows (Programador de tareas)

1. Abra el **Programador de tareas** (taskschd.msc).
2. Seleccione **Crear tarea** y asigne un nombre, por ejemplo Cloudflare DDNS.
3. En la pestaña **Desencadenadores**, cree un desencadenador diario que se repita cada cinco minutos de forma indefinida.
4. En la pestaña **Acciones**, añada una acción del tipo **Iniciar un programa**.
5. Configure los siguientes campos, adaptando las rutas según sea necesario:

   | Campo | Ejemplo |
   | --- | --- |
   | Programa o script | C:\cloudflare-ddns\.venv\Scripts\python.exe |
   | Agregar argumentos | "C:\cloudflare-ddns\cloudflare_ddns.py" --config "C:\cloudflare-ddns\config.ini" --log-file "C:\cloudflare-ddns\ddns.log" |
   | Iniciar en | C:\cloudflare-ddns |

6. Configure la tarea para que no inicie una nueva instancia si la anterior sigue en ejecución.
7. Utilice una cuenta con los permisos necesarios sobre los archivos, sin solicitar elevación de privilegios administrativos.
8. Guarde la tarea, ejecútela manualmente desde el Programador de tareas y compruebe el resultado y los registros de actividad.

Si utiliza `api_token_env`, asegúrese de que la cuenta y el entorno de la tarea tengan acceso a la variable. Un token definido en una sesión interactiva de PowerShell no está disponible automáticamente para la tarea programada.

### macOS

Puede utilizar launchd o cron. Especifique las rutas absolutas del intérprete de Python, el script, el archivo INI y el archivo de registro, siguiendo los mismos principios de los ejemplos anteriores.

## Seguridad y limitaciones

- Utilice preferentemente tokens de API restringidos a la zona necesaria y evite la Global API Key en nuevas instalaciones.
- Nunca publique credenciales, incluidas las almacenadas en archivos INI personalizados. El archivo `.gitignore` excluye `config.ini`, `cfg_atualiza-ip.ini` y `.env`, pero no excluye automáticamente todos los archivos INI con otros nombres ni los archivos que Git ya rastrea.
- En Linux/macOS, restrinja el acceso al archivo de configuración con `chmod 600 config.ini`. En Windows, limite los permisos NTFS a la cuenta que ejecuta el script y a los administradores autorizados.
- Si se expone una credencial, revóquela inmediatamente y genere otra. Eliminar un archivo o un commit no invalida el secreto.
- El script detecta la IP pública mediante servicios externos: ipify, ipinfo.io y SeeIP, según la familia IP. Estos servicios reciben la dirección IP de origen de la solicitud, pero no las credenciales de Cloudflare.
- La detección utiliza la ruta de red de salida del proceso. Las VPN, los proxies, las conexiones múltiples o CGNAT pueden hacer que se detecte una dirección distinta de la esperada.
- DDNS no proporciona una IP pública dedicada, no evita CGNAT, no abre puertos, no modifica las reglas del cortafuegos ni establece conectividad IPv6.
- La dirección IPv6 detectada es la dirección pública que utiliza el equipo al conectarse al servicio externo. Compruebe que sea la dirección destinada a recibir conexiones entrantes, especialmente si se utilizan direcciones temporales de privacidad.
- En los registros con proxy activado, las consultas DNS públicas pueden devolver direcciones IP de Cloudflare en lugar de la IP de origen. El script consulta la API y no se limita a la resolución DNS pública.
- El script no realiza por sí solo la conmutación por error (failover) entre proveedores de Internet ni permite seleccionar una interfaz de salida por sección.
- Los archivos de registro se amplían de forma acumulativa. Configure una rotación externa de logs para las ejecuciones periódicas.

## Solución de problemas

| Síntoma | Qué comprobar |
| --- | --- |
| Could not read configuration file | Compruebe la ruta del archivo INI, la codificación UTF-8 y los permisos de lectura. |
| Missing configuration option | Compruebe los campos obligatorios de la sección. |
| Environment variable ... is missing or empty | Defina la variable en el entorno del proceso que ejecuta el script. |
| HTTP status 401 o 403 | Compruebe las credenciales, la fecha de caducidad, el alcance de la zona, los permisos DNS y las posibles restricciones de IP de origen. |
| HTTP status 404 | Compruebe los identificadores de la zona y del registro. |
| DNS record not found | Compruebe el nombre y el tipo, o utilice --create-record para crear el registro. |
| Multiple matching DNS records | Ejecute get-record-id.py y proporcione el Record ID exacto en el archivo INI. |
| Acesso negado (acceso denegado en get-record-id.py) | Compruebe la validez, el alcance y los permisos DNS Read/Edit del token; la herramienta informa del estado HTTP y de los posibles códigos de error de Cloudflare. |
| HTTP status 429 | Reduzca la frecuencia de ejecución y compruebe los límites de solicitudes de la API. |
| Could not discover a valid public IPv4/IPv6 address | Compruebe la conectividad de la familia IP correspondiente, las reglas del cortafuegos y el acceso a servicios externos. |
| Cloudflare record ... does not match configuration | Compruebe el identificador, el nombre DNS completo y el tipo de registro. |
| unchanged | La dirección almacenada ya coincide con la IP pública. No es un error. |
| would change | El modo de simulación detectó un cambio sin modificar el registro. |

Para realizar un diagnóstico, ejecute:

~~~bash
python cloudflare_ddns.py --dry-run --verbose
~~~

## Pruebas

Las pruebas unitarias utilizan el módulo `unittest` de la biblioteca estándar de Python y simulan las solicitudes HTTP. No requieren tokens reales ni modifican registros DNS.

Desde el directorio raíz del repositorio, tras instalar las dependencias:

~~~bash
python -m unittest discover -s tests -v
~~~

El flujo de trabajo de [GitHub Actions](https://github.com/rmbinformatica/cloudflare-ddns/actions) está configurado para ejecutar las pruebas en Linux, Windows y macOS.

## Contribuciones y licencia

Las sugerencias, correcciones y contribuciones son bienvenidas. Abra una [issue](https://github.com/rmbinformatica/cloudflare-ddns/issues) o envíe una pull request. Al informar de un problema, elimine de sus ejemplos las credenciales, direcciones y otros datos confidenciales.

El proyecto se distribuye bajo la [licencia MIT](LICENSE).

**Autor:** [Renato Monteiro Batista](https://github.com/renatomb)  
**Mantenimiento:** [RMB Informática](https://rmbinformatica.com)  
**Repositorio oficial:** [rmbinformatica/cloudflare-ddns](https://github.com/rmbinformatica/cloudflare-ddns)

Este es un proyecto independiente y no está afiliado oficialmente a Cloudflare.
