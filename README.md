# Cloudflare DDNS

**Português (Brasil)** | [English](README.en.md) | [Italiano](README.it.md) | [Français](README.fr.md) | [Deutsch](README.de.md) | [Español](README.es.md)

![Versão](https://img.shields.io/badge/vers%C3%A3o-1.2.0-blue)
[![Licença MIT](https://img.shields.io/badge/licen%C3%A7a-MIT-green)](LICENSE)
[![Tests](https://github.com/rmbinformatica/cloudflare-ddns/actions/workflows/tests.yml/badge.svg)](https://github.com/rmbinformatica/cloudflare-ddns/actions/workflows/tests.yml)

Atualizador leve de DNS dinâmico (DDNS) para a Cloudflare, desenvolvido em Python para administradores de sistemas, provedores de serviços de TI (MSPs), servidores locais e ambientes self-hosted.

Mantenha seus registros DNS sincronizados com o endereço IP público da conexão à internet, mesmo quando o provedor alterar esse endereço. Um único script pode atualizar registros IPv4 e IPv6 de diferentes domínios, zonas e contas Cloudflare.

Desenvolvido por [Renato Monteiro Batista](https://github.com/renatomb) e mantido pela [RMB Informática](https://rmbinformatica.com).

## Sumário

- [Características](#características)
- [Requisitos](#requisitos)
- [Instalação](#instalação)
- [Preparação na Cloudflare](#preparação-na-cloudflare)
- [Configuração](#configuração)
- [Execução e parâmetros](#execução-e-parâmetros)
- [Agendamento automático](#agendamento-automático)
- [Segurança e limitações](#segurança-e-limitações)
- [Solução de problemas](#solução-de-problemas)
- [Testes](#testes)
- [Contribuições e licença](#contribuições-e-licença)

## Características

- Suporte a registros DNS do tipo A (IPv4) e AAAA (IPv6).
- Múltiplos registros, zonas, domínios e contas em um único arquivo INI.
- Autenticação por API Token com escopo restrito e compatibilidade com a Global API Key.
- Credenciais por seção, diretamente no INI ou por variáveis de ambiente.
- Busca automática do Record ID por nome e tipo quando omitido, com criação opcional via `--create-record`.
- Consulta do registro existente antes de atualizar: se o endereço não mudou, nenhuma alteração é enviada.
- Atualização parcial via PATCH, enviando apenas o novo endereço IP e preservando as demais propriedades do registro.
- Validação do IP público e conferência do identificador, nome e tipo do registro antes da escrita.
- Serviços alternativos de descoberta de IP e cache por versão de IP durante cada execução.
- Timeouts HTTP configuráveis, tratamento de erros e continuidade do processamento das demais seções em caso de falha operacional.
- Simulação com --dry-run, seleção de seções, logs e códigos de saída.
- Execução em Linux, Windows e macOS, sem necessidade de Docker ou serviço residente.

### Como funciona

1. O script lê o arquivo de configuração.
2. Obtém e valida o endereço público da família IP correspondente.
3. Consulta o registro DNS na API da Cloudflare (por ID ou nome e tipo). Se não existir, pode criá-lo mediante `--create-record`.
4. Compara os endereços. Se forem iguais, não altera o registro.
5. Se forem diferentes, envia apenas o campo content por PATCH e verifica a resposta.
6. Registra o resultado e processa a próxima seção.

Cada execução termina após processar as seções selecionadas. Para atualizações periódicas, utilize o agendador do sistema operacional.

## Requisitos

- Python 3.10 ou superior (versões 3.10 e 3.13 incluídas na matriz de testes do projeto).
- Biblioteca Python requests.
- Conectividade HTTPS com a API da Cloudflare e os serviços de descoberta de IP.
- Uma zona DNS administrada pela Cloudflare. Os registros A ou AAAA podem ser criados pelo script com `--create-record`.
- Acesso autorizado à API da Cloudflare.

## Instalação

Clone o repositório:

~~~bash
git clone https://github.com/rmbinformatica/cloudflare-ddns.git
cd cloudflare-ddns
~~~

### Linux e macOS

Recomenda-se utilizar um ambiente virtual:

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

Nos exemplos seguintes, o comando python pressupõe que o ambiente virtual esteja ativo ou que o interpretador correto esteja no PATH. No Windows, se preferir não ativar o ambiente virtual, substitua python por .\.venv\Scripts\python.exe.

## Preparação na Cloudflare

### 1. Crie ou identifique o registro DNS

1. Acesse o [painel da Cloudflare](https://dash.cloudflare.com/).
2. Selecione a conta e o domínio que deseja atualizar.
3. Entre em **DNS > Records** (Registros).
4. Se o registro ainda não existir, escolha **Add record** e configure:
   - **Type:** A para IPv4 ou AAAA para IPv6.
   - **Name:** o subdomínio desejado (por exemplo, vpn) ou @ para o domínio raiz.
   - **IP address:** o endereço atual correspondente ao serviço.
   - **Proxy status:** escolha conforme a aplicação. Para acesso direto a uma VPN ou SSH, normalmente utilize **DNS only**.
   - **TTL:** defina conforme sua necessidade.
5. Salve o registro.

Se preferir, pule a criação manual: use `--create-record` conforme os exemplos adiante. Para dual-stack, configure um registro A e outro AAAA, mesmo quando ambos utilizarem o mesmo nome. O script não exclui registros.

### 2. Obtenha o Zone ID

1. No painel, abra o domínio que deseja administrar.
2. Acesse **Overview** (Visão geral).
3. Localize o campo **Zone ID**, normalmente na área de informações da API, e copie seu valor.

Não confunda Zone ID com Account ID. Cada zona possui seu próprio identificador.

Referência: [Como localizar os identificadores na Cloudflare](https://developers.cloudflare.com/fundamentals/account/find-account-and-zone-ids/).

### 3. Crie um Scoped API Token (recomendado)

Um API Token com escopo restrito limita as permissões e as zonas que a credencial pode acessar. Diferentemente da Global API Key, não é necessário conceder acesso a todos os recursos do usuário.

1. Entre em [My Profile > API Tokens](https://dash.cloudflare.com/profile/api-tokens).
2. Clique em **Create Token**.
3. Escolha o modelo **Edit zone DNS** ou crie um token personalizado.
4. Defina um nome identificável, como Cloudflare DDNS - example.com.
5. Em **Permissions**, confira a permissão abaixo:

   | Categoria | Recurso | Permissão |
   | --- | --- | --- |
   | Zone | DNS | Edit |

   A permissão DNS Edit (DNS Write na documentação da API) permite consultar e modificar registros DNS. Não é necessário conceder permissões administrativas adicionais para o script, pois os identificadores são fornecidos na configuração.

6. Em **Zone Resources**, restrinja o acesso:

   | Regra | Escopo | Domínio |
   | --- | --- | --- |
   | Include | Specific zone | example.com |

   Se houver mais de uma conta, selecione a conta e a zona corretas. Para clientes diferentes, prefira tokens separados. Evite selecionar todas as zonas sem necessidade.

7. Se o endereço público da máquina for dinâmico, não restrinja o token ao IP público atual em **Client IP Address Filtering**, pois uma mudança de IP poderia impedir a própria atualização. Utilize essa restrição apenas se houver uma origem de saída estável apropriada.
8. Opcionalmente, configure a validade do token e planeje sua renovação antes do vencimento.
9. Avance para o resumo, confira o escopo e confirme em **Create Token**.
10. Copie o segredo do token e armazene-o em local seguro. A Cloudflare não volta a exibir o segredo original depois dessa etapa.

> [!IMPORTANT]
> A permissão DNS Edit abrange os registros DNS de toda a zona autorizada, não apenas o host configurado no script. Utilize o menor escopo possível e nunca publique o token em um repositório.

Referência oficial: [Create API token](https://developers.cloudflare.com/fundamentals/api/get-started/create-token/).

### 4. Obtenha o Record ID

O Record ID identifica um registro DNS específico dentro da zona. Os registros A e AAAA têm IDs diferentes, ainda que possuam o mesmo nome.

Este campo agora é opcional: deixe `record_id` vazio para que o atualizador localize um registro pelo nome e tipo. Caso existam vários registros com o mesmo nome e tipo, informe o ID exato. Para consultá-lo manualmente, use o utilitário interativo abaixo, que solicita o token sem exibi-lo na tela.

Execute o script `get-record-id.py`:

~~~bash
python get-record-id.py
~~~

Forneça as informações solicitadas, exemplo de resposta (valores fictícios):

~~~text
Record ID: 00000000000000000000000000000001
Tipo: A | Nome: vpn.example.com | IP: 192.0.2.10
~~~

Copie o valor exibido em Record ID para o INI, se desejar. Se houver vários resultados, selecione o registro correto conferindo também o endereço atual. Se não houver resultados, confira o nome DNS completo, o tipo, a zona e a existência do registro.

Referência oficial: [List DNS Records](https://developers.cloudflare.com/api/resources/dns/subresources/records/methods/list/).

## Configuração

Copie [config.example.ini](config.example.ini) para config.ini e edite os valores de acordo com sua instalação. Salve o arquivo em UTF-8.

Cada seção do INI representa um registro DNS. Os identificadores nos exemplos são fictícios e devem ser substituídos pelos IDs reais, de 32 caracteres hexadecimais.

### Campos disponíveis

| Campo | Descrição |
| --- | --- |
| zone_id | Identificador da zona Cloudflare. Obrigatório. |
| record_id | Identificador do registro DNS. Opcional; vazio ou ausente ativa a busca por nome e tipo. |
| host_record | Nome DNS completo, por exemplo vpn.example.com. Obrigatório. |
| record_type | A ou AAAA. Opcional se o nome da seção terminar em ipv4 ou ipv6. |
| api_token | Token informado diretamente no INI. |
| api_token_env | Nome da variável de ambiente que contém o token. |
| x_auth_email | E-mail da conta (autenticação legada). |
| x_auth_key | Global API Key (autenticação legada). |
| x_auth_email_env | Nome da variável de ambiente que contém o e-mail. |
| x_auth_key_env | Nome da variável de ambiente que contém a Global API Key. |

**Escolha uma forma de informar o token:** use `api_token = SEU_API_TOKEN` para colar o token diretamente no INI local ou `api_token_env = CLOUDFLARE_API_TOKEN` para indicar o nome de uma variável de ambiente previamente definida. Comente ou remova a outra opção; não utilize ambas simultaneamente. O mesmo vale para cada par de campos legados. Um API Token configurado tem prioridade sobre as credenciais legadas; remova os campos antigos após a migração.

Sem record_type, a família IP é inferida pelo sufixo ipv4 ou ipv6 do nome da seção. Com record_type, o tipo explícito prevalece.

### Exemplo 1 — IPv4 com API Token no INI

~~~ini
[vpn_ipv4]
zone_id = 00000000000000000000000000000001
record_id = 00000000000000000000000000000002
host_record = vpn.example.com
api_token = SEU_API_TOKEN
~~~

É a opção mais simples para um arquivo local com permissões restritas. O token não deve ser incluído no arquivo de exemplo público.

### Exemplo 2 — IPv6 com variável de ambiente

~~~ini
[servidor_ipv6]
zone_id = 00000000000000000000000000000001
record_id = 00000000000000000000000000000003
host_record = servidor.example.com
api_token_env = CLOUDFLARE_API_TOKEN
~~~

No INI, informe o nome da variável, não seu conteúdo. Antes de executar o script, disponibilize a variável no ambiente do processo.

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

Essas variáveis são definidas na sessão atual e herdadas pelos processos iniciados nela. Em uma tarefa agendada, configure-as no ambiente da própria tarefa ou utilize um INI protegido. O script não lê arquivos .env automaticamente.

Para remover a variável ao terminar, utilize unset CLOUDFLARE_API_TOKEN no Bash ou Remove-Item Env:CLOUDFLARE_API_TOKEN no PowerShell.

### Exemplo 3 — Dual-stack (IPv4 e IPv6)

~~~ini
[servidor_ipv4]
zone_id = 00000000000000000000000000000001
record_id = 00000000000000000000000000000002
host_record = servidor.example.com
api_token_env = CLOUDFLARE_API_TOKEN

[servidor_ipv6]
zone_id = 00000000000000000000000000000001
record_id = 00000000000000000000000000000003
host_record = servidor.example.com
api_token_env = CLOUDFLARE_API_TOKEN
~~~

Cada registro utiliza seu próprio Record ID. O token pode ser compartilhado entre os registros da mesma zona.

### Exemplo 4 — Múltiplos domínios e contas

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
host_record = acesso.example.net
api_token_env = TOKEN_CLIENTE_B
~~~

Cada seção possui credenciais independentes e pode apontar para uma conta ou zona diferente. Os nomes das seções são livres quando record_type é informado.

**Atenção:** todos os registros da mesma família IP recebem o endereço público descoberto a partir da máquina executora. Para atualizar sites físicos com diferentes conexões públicas, execute o script em cada local, com as respectivas configurações.

### Exemplo 5 — Compatibilidade com Global API Key

~~~ini
[ipv4]
zone_id = 00000000000000000000000000000001
record_id = 00000000000000000000000000000002
host_record = vpn.example.com
x_auth_email = usuario@example.com
x_auth_key = SUA_GLOBAL_API_KEY
~~~

O método legado continua funcionando. O script emite um aviso recomendando a utilização de um API Token restrito.

### Exemplo 6 — Localizar ou criar um registro automaticamente

~~~ini
[novo_ipv4]
zone_id = 00000000000000000000000000000001
record_id =
host_record = novo.example.com
api_token = SEU_API_TOKEN
~~~

Com `record_id` vazio, o script pesquisa o nome completo e o tipo na zona informada. Se encontrar exatamente um registro, atualiza-o normalmente; se encontrar vários, exige o Record ID para evitar alterar o registro errado.

Para simular a criação:

~~~bash
python cloudflare_ddns.py -s novo_ipv4 --create-record --dry-run
~~~

Para criar o registro se ainda não existir (ou atualizar se já existir):

~~~bash
python cloudflare_ddns.py -s novo_ipv4 --create-record
~~~

A criação usa o IP público descoberto, TTL automático e **DNS only** (proxy desativado). Ajuste o proxy e TTL no painel posteriormente, se necessário; as próximas atualizações preservarão essas propriedades. O script informa o ID encontrado ou criado nos logs e não modifica o INI. Você pode deixar o ID vazio para localizar o registro em cada execução.

Se um ID explicitamente informado deixou de existir, `--create-record` permite procurar novamente por nome e tipo após uma resposta de registro não encontrado. Corrija o ID no INI ou deixe-o vazio para futuras execuções. Erros de autenticação, permissão ou rede não são tratados como ausência de registro. Sem a opção, nenhum registro é criado.

### Migração do script antigo

Se você já utilizava atualiza-ip-cloudflare.py no [repositório original](https://github.com/renatomb/scripts_python):

1. Instale a versão atual conforme as instruções deste README.
2. Copie seu arquivo cfg_atualiza-ip.ini existente para config.ini ou selecione-o com --config.
3. Execute primeiro com --dry-run.
4. Confira os resultados e, estando corretos, atualize o comando da sua tarefa agendada.
5. Quando possível, substitua a Global API Key por um API Token restrito.

Não é necessário alterar os nomes e campos das seções antigas para migrar uma configuração válida.

## Execução e parâmetros

O arquivo config.ini é procurado no diretório de trabalho atual, não necessariamente no diretório do script.

Primeiro teste a configuração sem modificar o DNS:

~~~bash
python cloudflare_ddns.py --dry-run -v
~~~

Execute normalmente quando estiver pronto:

~~~bash
python cloudflare_ddns.py
~~~

### Parâmetros disponíveis

| Parâmetro | Descrição |
| --- | --- |
| -h, --help | Exibe a ajuda da linha de comando. |
| --version | Exibe a versão do script. |
| -c, --config ARQUIVO | Seleciona o INI. Padrão: config.ini. |
| -s, --section SEÇÃO | Processa apenas a seção indicada. Pode ser repetido. |
| --timeout SEGUNDOS | Timeout positivo de conexão/leitura por requisição HTTP. Padrão: 10 segundos. |
| --dry-run | Consulta os serviços e a API, mas não altera o DNS. |
| --create-record | Cria um registro ausente após consulta por nome e tipo. Pode ser combinado com --dry-run. |
| --log-file ARQUIVO | Acrescenta os logs a um arquivo, além da saída padrão de diagnóstico (stderr). |
| -v, --verbose | Ativa mensagens de diagnóstico detalhadas. |

### Exemplos

Exibir a versão e a ajuda:

~~~bash
python cloudflare_ddns.py --version
python cloudflare_ddns.py --help
~~~

Usar um arquivo de configuração diferente:

~~~bash
python cloudflare_ddns.py --config cliente01.ini
~~~

Selecionar somente um registro:

~~~bash
python cloudflare_ddns.py --section servidor_ipv4
~~~

Selecionar duas seções:

~~~bash
python cloudflare_ddns.py -s servidor_ipv4 -s servidor_ipv6
~~~

Simular a atualização com um timeout maior:

~~~bash
python cloudflare_ddns.py -c config.ini --timeout 20 --dry-run -v
~~~

Salvar logs em arquivo:

~~~bash
python cloudflare_ddns.py --log-file ddns.log
~~~

Combinar opções:

~~~bash
python cloudflare_ddns.py -c cliente01.ini -s vpn_ipv4 --timeout 15 --log-file cliente01.log
~~~

O modo dry-run exige conexão de rede e credenciais válidas. Ele informa o que seria atualizado ou, com --create-record, criado, mas não testa a permissão efetiva de escrita nem envia PATCH ou POST.

### Logs

Exemplos ilustrativos:

~~~text
2026-11-28 12:00:00 INFO [vpn_ipv4] vpn.example.com unchanged (198.51.100.10)
2026-11-28 12:05:00 INFO [vpn_ipv4] vpn.example.com updated: 198.51.100.10 -> 198.51.100.20
2026-11-28 12:05:00 INFO Completed: 1 successful, 0 failed
~~~

As mensagens de execução são emitidas em inglês. Os logs de operação não incluem o token, a chave global nem o corpo bruto das respostas HTTP. Entretanto, podem conter os nomes dos hosts e os endereços IP.

### Códigos de saída

| Código | Significado |
| --- | --- |
| 0 | Todas as seções selecionadas foram processadas com sucesso, inclusive registros inalterados ou simulações bem-sucedidas. |
| 1 | Pelo menos uma seção apresentou falha operacional. As demais são processadas. |
| 2 | Erro de configuração global ou de inicialização, arquivo de log inacessível ou parâmetros inválidos. |

No Bash, consulte o código imediatamente após executar o script com echo $?. No PowerShell, utilize $LASTEXITCODE.

## Agendamento automático

O Cloudflare DDNS executa uma atualização por chamada. Utilize cron ou o Agendador de Tarefas do Windows para executá-lo periodicamente.

### Linux (cron)

Supondo uma instalação em /opt/cloudflare-ddns com ambiente virtual em .venv e um INI local protegido:

~~~bash
crontab -e
~~~

Exemplo para executar a cada cinco minutos:

~~~cron
*/5 * * * * /opt/cloudflare-ddns/.venv/bin/python /opt/cloudflare-ddns/cloudflare_ddns.py --config /opt/cloudflare-ddns/config.ini --log-file /opt/cloudflare-ddns/ddns.log
~~~

Ajuste os caminhos e utilize uma conta sem privilégios administrativos, com acesso de leitura à configuração e de escrita ao arquivo de log. Caso use variáveis de ambiente, disponibilize-as de forma segura para o processo iniciado pelo cron; a sessão interativa não é herdada automaticamente.

Utilize nosso [Gerador Online de Crontab](https://rmbinformatica.com.br/crontab/) para uma gerar outras configurações de agendamento.

### Windows (Agendador de Tarefas)

1. Abra o **Agendador de Tarefas** (taskschd.msc).
2. Escolha **Criar Tarefa** e dê um nome, por exemplo Cloudflare DDNS.
3. Na aba **Disparadores**, crie um disparador diário que se repita a cada cinco minutos, indefinidamente.
4. Na aba **Ações**, adicione uma ação do tipo **Iniciar um programa**.
5. Configure os campos, adaptando os caminhos:

   | Campo | Exemplo |
   | --- | --- |
   | Programa/script | C:\cloudflare-ddns\.venv\Scripts\python.exe |
   | Adicionar argumentos | "C:\cloudflare-ddns\cloudflare_ddns.py" --config "C:\cloudflare-ddns\config.ini" --log-file "C:\cloudflare-ddns\ddns.log" |
   | Iniciar em | C:\cloudflare-ddns |

6. Configure a tarefa para não iniciar uma nova instância se a anterior ainda estiver em execução.
7. Utilize uma conta com as permissões necessárias nos arquivos, sem exigir elevação administrativa.
8. Salve, execute manualmente pelo agendador e verifique o resultado e os logs.

Se utilizar api_token_env, certifique-se de que a conta e o ambiente da tarefa tenham acesso à variável. O token de uma sessão PowerShell interativa não estará automaticamente disponível na tarefa.

### macOS

É possível utilizar launchd ou cron. Informe os caminhos absolutos do interpretador, do script, do INI e do arquivo de log, seguindo o mesmo princípio dos exemplos anteriores.

## Segurança e limitações

- Prefira API Tokens restritos à zona necessária e evite a Global API Key em novas instalações.
- Nunca publique credenciais, inclusive em arquivos INI personalizados. O .gitignore protege os nomes config.ini, cfg_atualiza-ip.ini e .env, mas não protege automaticamente todo arquivo INI com outro nome nem arquivos já rastreados pelo Git.
- No Linux/macOS, restrinja o arquivo de configuração com chmod 600 config.ini. No Windows, ajuste as permissões NTFS à conta executora e aos administradores autorizados.
- Caso uma credencial seja exposta, revogue-a imediatamente e gere outra; excluir um arquivo ou commit não invalida o segredo.
- O script detecta o IP público por serviços externos: ipify, ipinfo.io e SeeIP, conforme a família IP. Esses serviços recebem o endereço de origem da requisição, mas não recebem as credenciais da Cloudflare.
- A descoberta utiliza a rota de saída do processo. VPNs, proxies, múltiplos links ou CGNAT podem produzir um endereço diferente daquele esperado.
- O DDNS não fornece IP público dedicado, não contorna CGNAT, não abre portas, não altera regras de firewall e não cria conectividade IPv6.
- O IPv6 descoberto é o endereço público utilizado pela máquina na conexão com o serviço externo. Verifique se ele corresponde ao endereço que deve receber conexões, especialmente se houver endereços temporários de privacidade.
- Para registros com proxy habilitado, consultas DNS públicas podem retornar os IPs da Cloudflare, não o IP de origem. O script consulta a API, e não apenas a resolução DNS pública.
- O script não realiza failover entre provedores de internet por conta própria, nem permite escolher uma interface de saída por seção.
- Os logs em arquivo são cumulativos; configure rotação externa se executar o script continuamente.

## Solução de problemas

| Sintoma | Verificação |
| --- | --- |
| Could not read configuration file | Confira o caminho do INI, a codificação UTF-8 e as permissões de leitura. |
| Missing configuration option | Confira os campos obrigatórios da seção. |
| Environment variable ... is missing or empty | Defina a variável no ambiente do processo que executa o script. |
| HTTP status 401 ou 403 | Verifique a credencial, a validade, o escopo da zona, as permissões DNS e eventuais restrições de origem. |
| HTTP status 404 | Confira os identificadores da zona e do registro. |
| DNS record not found | Confira o nome e tipo ou use --create-record para criar o registro. |
| Multiple matching DNS records | Consulte get-record-id.py e informe o Record ID exato no INI. |
| Acesso negado (get-record-id.py) | Confira validade, escopo e permissões DNS Read/Edit do token; o utilitário informa o código HTTP e eventuais códigos da Cloudflare. |
| HTTP status 429 | Reduza a frequência de execução e verifique os limites da API. |
| Could not discover a valid public IPv4/IPv6 address | Verifique a conectividade da família IP, o firewall e o acesso aos serviços externos. |
| Cloudflare record ... does not match configuration | Confira o ID, o nome DNS completo e o tipo do registro. |
| unchanged | O endereço armazenado já corresponde ao IP público. Não é um erro. |
| would change | O modo de simulação identificou uma mudança, sem alterar o registro. |

Para diagnosticar, execute:

~~~bash
python cloudflare_ddns.py --dry-run --verbose
~~~

## Testes

Os testes unitários utilizam unittest da biblioteca padrão e simulam as requisições HTTP; não precisam de tokens reais nem modificam registros DNS.

Na raiz do repositório, com as dependências instaladas:

~~~bash
python -m unittest discover -s tests -v
~~~

O workflow de [GitHub Actions](https://github.com/rmbinformatica/cloudflare-ddns/actions) está configurado para executar a suíte em Linux, Windows e macOS.

## Contribuições e licença

Sugestões, correções e contribuições são bem-vindas. Abra uma [issue](https://github.com/rmbinformatica/cloudflare-ddns/issues) ou envie um pull request. Ao relatar problemas, remova credenciais, endereços e outros dados sensíveis dos exemplos.

O projeto é disponibilizado sob a [licença MIT](LICENSE).

**Autor:** [Renato Monteiro Batista](https://github.com/renatomb)  
**Manutenção:** [RMB Informática](https://rmbinformatica.com)  
**Repositório oficial:** [rmbinformatica/cloudflare-ddns](https://github.com/rmbinformatica/cloudflare-ddns)

Este é um projeto independente, sem afiliação oficial com a Cloudflare.
