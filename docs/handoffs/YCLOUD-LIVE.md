# Handoff — YCloud live

- Origin: https://github.com/zazacknazzo/rj-studio-ai.git
- Baseline exata: `973401786e1c72400877a69b25b58240c3f001a3`, igual a
  `origin/codex/waha-operations-20261202` na entrada.
- Branch autorizada: `codex/ycloud-live-20261205`.
- Escritor exclusivo desta branch: o chat no Acer, conforme transferência
  explícita do proprietário em 05/12/2026. O chat no Mac atua em leitura e
  revisão. A posse é humana; este documento não é lock. Preservar WIP, sem
  reescrita de histórico ou merge na main.
- Escopo: integração real YCloud, console existente e teste de uma hora com um
  participante explicitamente autorizado. Em 05/12, o proprietário também pediu
  fechamento AR-02 e aceitou o risco residual AUD-01; operação contínua ainda
  precisa de configuração própria. Este checkpoint não renova o teste vencido.
- SHA remota: consultar origin depois do push; não prever o hash deste documento.

## Executado

- Fetch, status limpo e baseline local/remota iguais; inspeção do Ticket 13,
  código operacional e documentação oficial YCloud atual.
- API autenticada: número/WABA correspondentes ao escopo privado, CONNECTED,
  qualidade GREEN e `isOnBizApp=true`. Nenhuma exclusão/desregistro ou nova
  migração do WhatsApp Business foi feita.
- Chave existente reutilizada e armazenada em arquivo 0600 fora do Git.
- Backup privado do banco e dos controles, pausa durável da autoridade WAHA,
  VM Colima parada e ausência do backend anterior. Marca `provider-retired`
  instalada; sessões/ledgers originais preservados. 54 mensagens antigas foram
  copiadas pela SQLite backup API para o banco YCloud selado.
- Knowledge/personality v11 continuam publicados no `intelligence.db` original.
  Não substituir pelos fatos do YAML público.
- Webhook real ativo para inbound, status e Business App echoes. URL fixa no
  Worker Cloudflare encaminha apenas ingresso para o túnel até o Mac. Teste de
  assinatura através do HTTPS: sem assinatura 403; bytes assinados válidos 204.
- Duas entradas reais do participante passaram pelo webhook e por OpenAI real
  (`gpt-6.1-sol`), criaram duas respostas e duas submissões, ambas `delivered`,
  com uma tentativa cada. A segunda resposta utilizou o assunto da primeira.
  Conteúdo, IDs de mensagem e contatos ficam somente na evidência privada.
- Console real mostrou YCloud, v11, entregas, conversa nova e histórico preservado.
  Autenticação/CSRF e APIs de Knowledge/conversas foram verificadas.
- Aplicativo macOS construído e assinatura ad hoc verificada; contém somente
  caminhos locais, nunca valores de credenciais. YCloud não inicia Docker.
- Reinicialização real do backend/console verificada: boot pausado, duas chamadas
  anteriores conservadas, Knowledge v11 e 4 mensagens da conversa presentes.
  Pausa/retomada da conversa via console autenticado retornaram 200; retomada
  global também foi executada dentro do mesmo prazo autorizado, sem novo envio.

## Validação própria

| Verificação | Resultado observado |
| --- | --- |
| Recorte inicial Telnyx sender + operações | 81 passaram |
| Suíte completa com guard Python e HOME sintético, durante implementação | 2658 passaram, 1379,98 s; zero skips/falhas |
| Recorte posterior YCloud + console + inteligência operacional | 39 passaram após correção do teste de restart/opt-out |
| Worker Cloudflare e protocolo existente | 16 passaram, zero skips/falhas |
| Ruff check/format, compileall, pip check, JS syntax, diff check | Aprovados no checkpoint local |

Não somar os recortes à suíte completa: há sobreposição. A suíte completa começou
antes dos últimos ajustes; o CI da SHA final deve confirmar a árvore publicada.
Falhas intermediárias preservadas nos logs privados: teste usava construtor
posicional para argumento keyword-only; runner de teste chamava executor em vez
do runner; fixture Miniflare exigiu o conversor v4 e uma compatibility date
suportada; novo teste de restart expôs carregamento prematuro de candidato
bloqueado, corrigido filtrando provider/participante antes do runner canônico.

## Riscos e pendências

AR-02 fechado no transporte YCloud estrito, conforme ADR0026; a atualização
substitui a avaliação aberta do primeiro checkpoint. AUD-01 permanece
tecnicamente aberto com aceite explícito do proprietário para operacionalização
YCloud. O gate externo conserva uso após pausa/redeploy; administração continua
na mesma conta Cloudflare. Não comprova independência de IAM ou de todos os restores.
O caminho Telnyx offline continua quarantinado. `externalId` não é idempotência.

A URL pública é fixa, mas a ligação ao backend depende do Mac e do túnel atual.
Após reinício completo, validar o túnel, atualizar `INGRESS_URL` e iniciar o
backend pausado. Não foi comprovado serviço 24/7, migração para Acer ou reinício
automático do sistema. Não criar uma nova chave de submissão para resolver unknown.

Intervenção e opt-out foram testados no pipeline sintético; ecos manuais reais
da equipe ainda não foram exercitados nesta sessão. O número pessoal autorizado
é o único que esta composição admite; os demais eventos são ignorados.

## Próxima ação exata

Checkpoint AR-02 parte da SHA publicada
`1d67323efd6582ed9a2416cbaddda09bb83e08cc`. Store genérico/legado negam YCloud;
sender/runner exigem o mesmo store estrito; permissão efêmera é vinculada à
resposta/owner/lease e consumida antes de witness e HTTP. Hash do witness cobre
os bytes HTTP exatos. Pausa durante resposta externa é permitida e rechecável.
Não há retry automático nem recuperação de permissão no restart.

Validação deste checkpoint: os três testes de contorno falharam antes da
correção. Recorte de 346 testes do núcleo/transportes/console passou com HOME
sintético e sockets IP bloqueados. Após o ajuste final de concorrência,
`tests/test_ycloud_live.py` passou com 55 casos no mesmo guard. Os recortes se
sobrepõem. Ruff check/format, compileall, pip check e diff check passaram.
CI anterior da SHA de entrada passou em
https://github.com/zazacknazzo/rj-studio-ai/actions/runs/47540809024;
não o confundir com o CI da nova SHA.

Backend real reiniciado com o transporte estrito; `/ready` autenticado confirmou
AR-02 fechado e AUD-01 aceito/aberto, boot pausado, egress falso, duas reservas
anteriores e Knowledge v11 preservados. Escopo privado e prazo permaneceram
iguais. Nenhuma mensagem real foi enviada neste fechamento.

Próximo comando: `git push origin codex/ycloud-live-20261205` após commit normal
e scan de segredos; verificar SHA de origin e CI integral com o mesmo head_sha.
Registrar o resultado do CI no relato de entrega.
Para nova retomada: fetch/status/este handoff, confirmar posse humana, ler o
estado privado e repetir `tests/test_ycloud_live.py` sem credenciais de runtime.
Nunca renovar o prazo ou liberar clientes por inferência de conexão/CI.

## Retomada no Acer — 05/12/2026

- Origin conferido após clone em pasta separada e `git fetch origin`. Branch
  `codex/ycloud-live-20261205`, checkout limpo, 0/0 e HEAD/origin em
  `00e4e407eb5818500b6a14d91773d84eb5e13e6e` na entrada. O checkout WAHA ficou
  separado. O run 47552619447 da baseline foi consultado e os dois jobs passaram.
- Na conta Windows original, `wsl.exe --version` saiu -1 (opção inválida),
  `wsl.exe --status` saiu -444 (arquivo do kernel WSL2 ausente) e
  `wsl.exe --list` saiu -1 e informou nenhuma distribuição instalada.
  Chave Lxss sem distribuições, raiz/marcador do pacote e `.wslconfig` ausentes.
  Indicadores de reinício do CBS e Windows Update ausentes. O auxiliar local
  `Atualizar-WSL-Acer.cmd` existe, sem relatório de execução nesta conferência.
  Solicitada a execução no Explorador com UAC. O diagnóstico original da Store,
  HRESULT 0x80070005, está no handoff do Acer incorporado desta branch.
- Preparado `scripts/windows/livia-acer-ycloud/Preparar-Ubuntu.ps1`. O script
  exige WSL já recuperado, protege a configuração pessoal, verifica marcador
  e caminho para reuso, valida SHA-256 do Ubuntu e importa somente
  `Livia-Acer` em WSL2. Confirma Ubuntu 24.04 e kernel WSL2 ao iniciar o guest.
  Usa a conta Windows original e dispensa a etapa de Docker.
- Verificações próprias no Acer: `Check-Package.ps1` da baseline passou no
  Windows PowerShell (12 casos de hardware/propriedade e argumentos).
  Parser do novo script e seis casos sintéticos passaram em Windows PowerShell:
  WSL insuficiente, hash inválido, configuração pessoal, registro sem posse,
  importação simulada e reuso simulado. `Get-FileHash -Algorithm SHA256`
  confirmou o rootfs oficial já disponível na pasta de trabalho:
  `8251e27ffff381a4af5f41dcb94d867de3e0d9774a9241908ab34555d99315ea`.
  A execução direta com o rootfs real saiu 1 em WSL insuficiente e a raiz de
  `Livia-Acer` permaneceu ausente. Ubuntu ainda não foi executado no Acer.

### Próxima ação no equipamento

Ler o relatório local do auxiliar elevado e conferir código de saída, recursos,
versão, status e eventual reinício do WSL. Com WSL pronto, na conta Windows
original, executar a partir do checkout YCloud:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/windows/livia-acer-ycloud/Preparar-Ubuntu.ps1 -UbuntuArchive <caminho-do-rootfs-verificado>
wsl.exe --list --verbose
```

Instalar Python/venv e dependências no filesystem Linux de `Livia-Acer`,
reproduzir `tests/test_ycloud_live.py` sem credenciais de operação e preparar
backend/console YCloud localmente. Preservar o limite de escopo e manter o
destino pausado. O script antigo de continuidade reacopla WAHA; não usá-lo
como comprovação YCloud.

### Dependências da transferência e da autorização

No Mac, verificar novamente a pausa e o egress antes do corte. Fazer a cópia
privada com origem parada e bases consistentes, por canal autenticado e
criptografado com chaves verificadas fora do transporte. Manter fora do Git,
chat e filesystem Windows compartilhado o JSON privado, a configuração
legada ainda exigida pelo console, `intelligence.db`, o banco YCloud, o
journal YCloud, o head witness, a marca de aposentadoria e demais evidências
e controles necessários. Conferir os caminhos reais e a integridade das
cópias antes de adaptar caminhos no destino. Os estados originais WAHA
permanecem preservados e aposentados na origem. Nenhuma sessão WAHA é
necessária para o transporte YCloud.

A janela YCloud atual faz parte do escopo autenticado do journal. Editar datas
no JSON quebraria esse vínculo. O witness também fixa prazo e limites fora do
processo. A continuidade precisa preservar o escopo histórico, os registros
de consumo/negação e a identidade do Durable Object, com autorização coerente
no runtime e no witness para o mesmo conjunto de destinatários. A reserva
mensal ainda precisa de configuração explícita na composição YCloud e prova
de carry, pausa, concorrência, mês civil e reinício. Reserva não é fatura.

Antes de mudar o destino HTTPS do Worker, comprovar o backend Acer pausado
com o estado copiado e impedir o backend Mac de voltar a emitir. Manter a
URL pública e trocar somente o destino no corte. Após o corte, validar
assinatura e controles sem reenviar resultados desconhecidos. Recuperação e
24/7 exigem teste real de boot do Windows, supervisão do WSL e medição de
recursos. Base, transferência, orçamento operacional, corte e continuidade
ainda não foram comprovados nesta retomada.

## Base real no Acer — 05/12/2026, após confirmação UAC

A posse permanece com este chat no Acer. Fetch/status confirmaram HEAD e origin
em `e3a26a2fa115c6b5bdb9769fb6db4c2e95ecef4f`, limpo, antes desta etapa.

### Causa, correção e WSL comprovados

O primeiro acionamento do auxiliar local confirmou os dois recursos em
`Enabled`, sem reinício pendente CBS/Windows Update. Parou antes do update
porque `ReadAllBytes` encontrou a saída redirecionada ainda aberta
(`IOException`, HRESULT `0x80131501`). A captura temporária foi corrigida
para `System.Diagnostics.Process`, leitura assíncrona dos dois streams e
`WaitForExit`, sem arquivos de saída compartilhados. Teste próprio com
`cmd.exe /u /c ... exit /b 6` preservou texto e saída 6.

Com UAC aprovado pelo proprietário, executou-se somente
`wsl.exe --update --web-download`. O relatório registra conclusão com saída
0. Houve registros sobrepostos de auxiliares no relatório temporário, ambos
com atualização/versão/status finais em 0. A versão foi conferida novamente
fora do auxiliar: WSL 3.0.5.0, kernel 6.18.58.1-1 e status padrão 2, saída 0.
O estado anterior era -444 / `0xFFFFFE44`, kernel ausente. O histórico da
falha Store 0x80070005 permanece no handoff Acer. O auxiliar completo antigo
de preparação Windows/Docker não foi reexecutado.

Na conta Windows original, executou-se:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/windows/livia-acer-ycloud/Preparar-Ubuntu.ps1 -UbuntuArchive <rootfs-local-verificado>
wsl.exe --list --verbose
wsl.exe -d Livia-Acer -u root --exec sh -c 'cat /etc/os-release; uname -r; free -m; df -h /; command -v python3'
```

O script saiu 0. Ubuntu 24.04 iniciou com
`6.18.58.1-microsoft-standard-WSL2`. Registro da distribuição confirmou
`Livia-Acer`, versão 2 e caminho do pacote
`%LOCALAPPDATA%\RJStudioLiviaAcer\WSL`, com marcador original.
Nenhuma distribuição anterior estava registrada. A configuração pessoal
`.wslconfig` estava ausente e continuou ausente. O aviso inicial de sessão
systemd root foi rechecado: `systemctl --failed` retornou zero unidades e
`user@0.service` estava ativo.

### Python e verificações próprias

No guest dedicado, conferidos arquitetura x86_64, Ubuntu 24.04, kernel WSL2 e
marcador `/etc/livia-acer-owned=livia-acer-preparation-v1`. Executados
`apt-get update -qq` e
`apt-get install -y --no-install-recommends python3-venv git curl ca-certificates`.
Criado usuário Linux `livia`, sem sudo, com home próprio. Python 3.12.3.

Como `livia`, clone da branch autorizada em `/home/livia/rj-studio-ai`,
origin/branch/SHA conferidos, depois:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install --disable-pip-version-check -q -r requirements/ci.lock
.venv/bin/python -m pip install --disable-pip-version-check -q --no-deps --no-build-isolation -e .
.venv/bin/python -m pip check
.venv/bin/python -c 'import rj_studio_ai.ycloud_live, rj_studio_ai.console; print("YCLOUD_IMPORTS_OK")'
.venv/bin/python scripts/check_telnyx_offline.py --python .venv/bin/python --output work/acer-ycloud-tests -- tests/test_ycloud_live.py tests/test_waha_monthly_budget.py
```

Dependências e imports passaram. Primeira execução teve **61 passaram e
7 falharam em 123,66s**, preservada em `work/acer-ycloud-tests`.
As falhas negavam ativação/claim/autorização. A reprodução instrumentada
demonstrou `ycloud_test_expired` quando o relógio retornava cerca de
14 segundos e ficava anterior ao começo da autorização sintética.

### Relógio do host e do guest

Windows estava aproximadamente 16 segundos adiantado. HEAD HTTPS Microsoft
e `w32tm /stripchart` contra Microsoft e Cloudflare concordaram com o
desvio. W32Time estava parado, inicialização Manual. Com UAC aprovado,
`Start-Service W32Time` e `w32tm /resync /rediscover` foram executados.
O comando informou falta de dados NTP, apesar da saída 0. A consulta seguiu
`Local CMOS Clock`, leap 3, sem sincronização comprovada. Não tratar essa
saída 0 como hora sincronizada.

Amostra Linux de 40s mostrou saltos repetidos de aproximadamente +16/-16s.
Parar `systemd-timesyncd` temporariamente eliminou os saltos repetidos,
mas deixou o guest adiantado. Com nova confirmação UAC, o auxiliar conferiu
duas datas HTTPS concordantes (Microsoft/Cloudflare), limite de divergência
e tempo de resposta, e usou `Set-Date` para corrigir o Windows.
`systemd-timesyncd` foi reiniciado no guest. Nova amostra Microsoft NTP
mediu aproximadamente +0,8s. Uma amostra Linux posterior registrou
40,900s de relógio civil / 40,091s monotônicos e **zero saltos**.
A sincronização automática persistente do Windows ainda precisa de validação
após boot e em prazo maior. Nenhuma configuração pessoal de NTP foi substituída.

Os mesmos 68 testes foram repetidos, com guard de sockets IP e HOME sintético,
em diretório novo `work/acer-ycloud-tests-clock-fixed`:
**68 passaram em 149,31s, zero falhas/skips**, saída 0. As verificações de
autorização do runtime permaneceram iguais. Ruff check, Ruff format
(456 arquivos), compileall de src e git diff check passaram no guest.
O CI da SHA publicada deste handoff precisa ser consultado após publicação.

### Transferência preparada e bloqueio atual

Instalado `age` no Ubuntu dedicado. Gerada identidade somente em
`/home/livia/.config/livia-transfer/acer.agekey` (0600, diretório 0700).
Somente o destinatário público foi exportado para o arquivo de saída deste
chat. Um roundtrip de criptografia/descriptografia com conteúdo sintético
passou. A chave privada não saiu do filesystem Linux nem foi publicada.

O proprietário informou que ainda não existe canal de transferência.
Preparadas instruções locais para produzir no Mac uma cópia consistente,
com origem parada, cifrada para esse destinatário e acompanhada de inventário
e referência privados dentro do arquivo protegido. O arquivo cifrado pode
chegar por USB ou outro meio privado. Informar neste chat apenas o caminho
local e SHA-256. Conferir posse/retirada do emissor de origem antes de copiar
e novamente no corte.

Amostras durante a preparação: guest com cerca de 1,86GiB de memória e 1GiB
de swap, Windows com aproximadamente 295–400MiB livres. Isso ainda não mede
capacidade da aplicação com dados reais. Backend e console foram importados
e exercitados em testes sintéticos, ainda sem configuração privada ou
serviços operacionais no Acer. Migração, orçamento operacional, witness
contínuo, destino HTTPS e boot sem login continuam pendentes.

Próximo passo exato: receber o arquivo `.tar.age` privado, verificar hash,
descriptografar como `livia` em diretório 0700 fora do checkout, inspecionar
inventário/caminhos e comparar a publicação, reservas, histórico e controles
antes de modificar os caminhos ou iniciar backend pausado. Não executar
o verificador WAHA como comprovação YCloud. A continuidade do prazo exige
preservar o escopo histórico e os registros externos no Durable Object atual.

## Cópia privada e implantação pausada no Acer — 05/12/2026

- O proprietário entregou o arquivo age e confirmou backend/painel Mac parados.
  A origem continua sem fence permanente segundo o manifesto. Para o ajuste
  administrativo Cloudflare, o proprietário indicou o chat do Mac.
- `Get-FileHash -Algorithm SHA256` conferiu o arquivo cifrado contra o
  `.sha256` entregue. `age -d` autenticou/descriptografou como `livia` em
  diretório Linux 0700 fora do Git e do filesystem Windows compartilhado.
  Tar inspecionado antes de extrair: 24 membros, somente arquivos/diretórios,
  sem caminhos absolutos, traversal ou links. Todos os 22 SHA-256 do manifesto
  passaram.
- O estado exportado usa a política contínua de ADR0027. Código e handoff de
  `296eb846d4c9a87b5f117f8049a051c5e85b11fd` foram inspecionados.
  Seu CI47559739166 passou nos dois jobs. Incorporado por merge normal com
  dois pais na branch Acer, sem alterar main ou a branch Mac:
  `97ed88092b70b934b86f45b7d7da635cbb15aa53` conserva
  `30f9a05` e `296eb84`. O CI47562169147 desse merge passou nos dois jobs.
- No Ubuntu, fetch/fast-forward até o merge, `pip check` e o runner oficial:
  `.venv/bin/python scripts/check_telnyx_offline.py --python .venv/bin/python
  --output work/acer-continuous-transfer-tests -- tests/test_ycloud_live.py
  tests/test_ycloud_continuous.py tests/test_waha_monthly_budget.py`.
  **83 passaram em 166,03s**, zero falhas/skips, HOME sintético e sockets IP
  bloqueados. Resultado próprio no Acer, distinto do CI de origem.

### Preservação e adaptação privadas

Validaram-se integridade SQLite, digest lógico e seal, MAC/cadeia/head/witness
dos journals YCloud e WAHA aposentado, âncora do ledger legado e digest da
publicação. Conhecimento ativo **v11, revisão8, 40 fatos, response_mode=llm**.
A referência privada e os dados originais extraídos ficaram preservados fora
do Git. Nenhuma conversa ou credencial está neste handoff.

A cópia de implantação fica em `/home/livia/.local/share/rj-studio`, com
diretórios0700 e arquivos0600. JSON de runtime adaptado somente nos quatro
caminhos YCloud/knowledge. Em `intelligence.db`, `settings.runtime.root`
foi adaptado por CAS ao legado aposentado copiado. Todas as tabelas de
publicação/histórico foram comparadas iguais e todos os demais arquivos
do manifesto permaneceram idênticos. O campo legado `sessions` continua
como referência histórica Mac: esses arquivos não foram exportados e não
são consumidos pelo runtime YCloud. As sessões originais ficam preservadas
na origem; não apresentar essa implantação como migração WAHA.

A validação de `YCloudJournal` refez o binding de escopo usando as datas
originais e confirmou modo contínuo. Uma consulta autenticada `status`
ao witness existente confirmou política local/remota iguais, ambos pausados,
duas chamadas anteriores e teto mensalR$50 disponível. Carry/reserva/ID
foram adotados do snapshot, sem reconfigurar política, zerar uso ou criar DO.

### Execução real local

Backend e console foram iniciados em loopback como `livia`, com logs0600
no Linux privado. `/ready` autenticado confirmou pausa, egress falso,
duas reservas, v11, mesma política e mesma reserva mensal. `/ops/test`
fez somente a leitura da conta YCloud e passou. Painel em8765 respondeu
via encaminhamento localhost do Windows.

APIs reais do painel passaram por bootstrap de uso único/login, resumo,
Knowledge e conversas. Resumo manteve política/limite/saldo; Knowledge
manteve v11/fatos40/llm. Sem autenticação, ready/summary recusaram401.
Mutação administrativa sem CSRF recusou403 e webhook sem assinatura recusou403.
O primeiro verificador local omitia Origin no login e recebeu403. Corrigido
para usar o mesmo protocolo do navegador. Também corrigido o acesso à
chave `active` da resposta Knowledge. São erros do verificador, não
mudanças nos controles da aplicação.

Adicionados os modelos `livia-ycloud.service` e `livia-console.service`
em `scripts/windows/livia-acer-ycloud/`. Instalados no guest dedicado com
permissão0644 após conferir seu marcador. `systemd-analyze verify`
passou. Os dois processos manuais foram encerrados por SIGTERM e aguardados;
`systemctl enable --now livia-ycloud.service livia-console.service`
iniciou ambos ativos como `livia`. Nova verificação real confirmou boot
pausado, v11, duas reservas e saldo preservados.

O launcher Windows `Abrir-Livia-Acer.cmd/.ps1` obtém um login efêmero
somente pelo loopback, abre o navegador e mantém um cliente WSL em primeiro
plano via `flock ... sleep infinity`, com processo Windows oculto.
Isso mantém o guest aberto para os serviços enquanto a sessão está presente.
Teste pelo Windows PowerShell inicialmente expôs perda de aspas duplas em
`python -c`; trocadas por aspas simples no código Python. Execução normal
posterior saiu0 e abriu o navegador. O código efêmero não é gravado em arquivo.
Isso não configura nem prova boot Windows sem login ou recuperação do túnel.

### HTTPS preparado e corte pendente

Instalado cloudflared2026.12.0 amd64 via release oficial. SHA-256 do pacote:
`463f9762f77350d19cccfa2e8a518f7d69465af9532ef68427c6d1f740c5417d`.
Comando executado como `livia`:
`cloudflared tunnel --url http://127.0.0.1:8002 --no-autoupdate --protocol http2`,
com log privado no Linux.

HTTPS externo do Acer passou com403 sem assinatura e204 para evento assinado
de tipo de validação sem cliente. Depois disso, pausa e duas reservas
continuaram iguais. Nenhuma inferência OpenAI ou submissão de mensagem foi
originada por estes testes.

A conexão atual é Quick Tunnel. A URL está somente na evidência privada e no
arquivo local de coordenação entregue ao proprietário. Ela pode mudar ao
recriar o processo. Não comprova24/7 nem recuperação após reboot.
A URL pública do Worker/YCloud não foi alterada pelo Acer nesta etapa.

O proprietário informou que o chat do Mac fará o ajuste Cloudflare. O Acer
não recebeu OAuth/token administrativo da conta. Foi entregue
`AJUSTE-FINAL-MAC.txt` nos outputs deste chat, com destino HTTPS e passos:
reconfirmar origem parada/retirada, desativar seu arranque operacional,
girar somente RUNTIME_KEY do Worker existente, preservar OPERATOR_KEY,
política e identidade do DO, manter pausado e enviar a nova chave somente
cifrada por age para o Acer. A rotação impede o runtime antigo de consumir
o witness com sua chave anterior, sem depender apenas de lock local.
Depois ajustar INGRESS_URL preservando o endpoint público. Para recuperação
durável, avaliar túnel persistente nos recursos gratuitos existentes,
sem contratar domínio/plano/hospedagem.

### Próximo passo exato

Aguardar retorno cifrado do ajuste Mac, seu caminho/hash e confirmação
sanitizada de origem retirada/Worker atualizado. No Acer, conferir hash,
descriptografar somente no Linux privado e comparar o recibo com o mesmo
Worker/DO/política. Adaptar apenas a chave de runtime nova na cópia de
implantação, reiniciar pausado e confirmar rejeição da chave antiga,
aceitação da nova para status e counters/reserva intactos. Validar o mesmo
webhook público de ponta a ponta antes de liberar o escopo aprovado.

Persistem o corte, túnel persistente, supervisão Windows/WSL, relógio
automático, teste de boot real e medição de capacidade. Não ativar novos
contatos, reenviar unknown, repor baseline pública ou declarar24/7.
Consultar o CI da SHA final deste checkpoint depois do push.

## Retorno Mac, chave rotacionada e conector persistente — 05/12/2026

- Entrada na branch Acer limpa em
  `5e3091d3c799e3007446eb3ffea4551def9693a8`, igual a origin após fetch.
  O retorno age entregue pelo proprietário teve SHA-256 conferido com o
  arquivo de checksum. Descriptografia autenticada como `livia` em
  diretório Linux0700, JSON0600, fora do Git e do filesystem compartilhado.
- Recibo do Mac informa origem parada, configuração retirada do boot e três
  launchers desabilitados. O ingresso público ainda não havia sido trocado:
  o antigo Quick Tunnel do Acer deixou de resolver após seu processo terminar.
  O Mac criou named Tunnel e VPC Service HTTP restrito a127.0.0.1:8002,
  preservando Worker, namespace DO, política e orçamento existentes.
- O Acer conferiu hashes da chave antiga/nova, Worker/conta da configuração
  privada, mesmo ID de política e counters. Aplicou somente
  `ycloud_witness_runtime_key` no JSON de implantação, mantendo backup0600.
  OPERATOR_KEY, escopo, datas originais, política, bancos e reservas foram
  preservados. Teste HTTP próprio ao mesmo witness retornou **403 para a
  chave antiga e200 para a nova**. Estado externo continua pausado,
  com revisões/counters/reserva iguais ao recibo.
- Credencial do named Tunnel foi conferida contra seu ID e o VPC Service do
  retorno, gravada em arquivo0600 no Linux privado. Nenhum segredo foi
  impresso, enviado ao Git ou incluído nos modelos de serviço.

### Conector e supervisão no equipamento

`livia-tunnel.service` executa como `livia` com o binário real
`/usr/bin/cloudflared`, `--protocol quic` e `--token-file`.
Instalado0644 após verificar o marcador de posse da distribuição.
`systemd-analyze verify` passou; backend e console foram reiniciados
pausados e `systemctl enable --now livia-tunnel.service` deixou os três
serviços ativos. O arquivo de log criado inicialmente pelo systemd como root
foi ajustado para dono `livia`, modo0600, permitindo a verificação privada.

Logs mostraram registros QUIC e a métrica loopback
`cloudflared_tunnel_ha_connections` confirmou **4 conexões atuais**.
Oito registros históricos no log não foram tratados como oito conexões
simultâneas. O conector permanece sob systemd, sem depender do processo
temporário de Quick Tunnel.

`Registrar-Inicio-Livia.ps1` verificou marcador/caminho/versão2 de
`Livia-Acer` na conta original e registrou
`RJStudio-Livia-Acer-WSL`. A tarefa usa token interativo desse usuário,
dispara após seu login e mantém `wsl.exe ... flock ... sleep infinity`
fora da árvore de processos do terminal do Codex. Execução atual Running,
resultado267009 (tarefa em execução), sem limite de duração e sem senha
armazenada. A tarefa existente só é reutilizada quando descrição, conta e
ação correspondem ao pacote. A tarefa não comprova boot sem login.

### Ingresso VPC preparado pelo Acer

No Worker, `INGRESS_MODE=vpc` exige binding VPC Service
`YCLOUD_INGRESS` e usa destino fixo
`http://127.0.0.1:8002/webhooks/ycloud`.
Mantém somente POST no caminho público de webhook, bytes e assinatura
originais, limite262144 bytes e timeout5s. Autorização/cookies/cabeçalhos
administrativos do cliente não são encaminhados. Query do cliente não
altera o destino. Binding ausente fecha com503; o modo legado continua
legível para os callers existentes. Comparação própria confirmou o trecho
`YCloudGate` e as funções de política/orçamento **idênticos** ao checkpoint.

A leitura de corpo acima do limite cancela o stream e responde413 sem
esperar uma promessa de cancelamento que podia ficar pendente. A primeira
execução ampliada revelou três testes cancelados por essa espera;
corrigido mantendo o cancelamento e retornando a recusa imediatamente.

### Testes próprios desta retomada

- Node22.23.5 Linux x64 instalado em diretório do usuário a partir de fonte
  oficial, SHA-256 conferido contra SHASUMS256 via HTTPS; dependências de teste
  instaladas com `npm ci --ignore-scripts --no-audit --no-fund`.
- `node --check src/ycloud-witness.mjs` passou.
- Recorte ingresso+witness passou com9 testes. Primeiro recorte teve duas
  falhas de fixture: Miniflare acrescenta Host/Content-Length e serializa
  Request.redirect entre bindings, e uma exceção no binding de fixture chega
  como resposta500. Corrigida a observação dos cabeçalhos de transporte e
  usado o Worker real diretamente para testar exceção/redirect manual.
- Suíte completa `node --test --test-concurrency=1 test/*.test.mjs`:
  **24 passaram em28,31s**, zero falhas/cancelamentos/skips, após a correção
  do cancelamento de corpo. Log anterior de21 aprovados/3 cancelados ficou
  preservado fora do Git.
- Configuração candidata VPC gerada somente no Linux privado a partir da
  configuração existente, com main local, `INGRESS_MODE=vpc` e
  `vpc_services` usando `YCLOUD_INGRESS`/service_id do recibo.
  `wrangler deploy --dry-run` passou. Nenhum deploy remoto foi feito pelo
  Acer, que continua sem OAuth/token administrativo Cloudflare.
- Parser/execução Windows PowerShell do registrador e estado real da tarefa
  conferidos. Validação de serviço, métricas QUIC e consultas ao witness
  foram executadas no Acer. Nenhuma reserva de modelo, inferência paga ou
  envio foi acionado por esta retomada.

### Próximo passo exato no Mac e no Acer

O chat do Mac, que tem o acesso Cloudflare, deve buscar a SHA publicada
pelo Acer, manter sua branch operacional intacta e implantar o mesmo Worker
com `INGRESS_MODE=vpc` e binding `YCLOUD_INGRESS` apontando ao VPC Service
já criado. A configuração de porta/host do serviço deve continuar restrita.
Preservar a chave de runtime já rotacionada, OPERATOR_KEY, endpoint público,
namespace/classe/identidade DO, migrações e estado. Manter autoridade pausada.
Os exemplos de configuração estão em `docs/operations/ycloud-live.md`.

Após confirmação sanitizada do deployment Mac, o Acer valida novamente
o endpoint público fixo: recusa sem assinatura, evento assinado sem cliente,
rotas administrativas indisponíveis, chave antiga403/nova200 e
política/consumo preservados. Só depois avaliar a liberação do escopo aprovado.
O conector estar conectado e o dry-run passar não comprovam o Worker
público já roteando pelo VPC.

Permanecem teste de boot real do Windows, funcionamento sem login,
recuperação após falha/rede/relógio e capacidade. A tarefa após login e os
serviços Linux são preparação observada; não declarar24/7 sem essas provas.
Consultar o CI da SHA final desta retomada após publicação.

## Corte público conferido pelo Acer e preparação do boot — 05/12/2026

O proprietário entregou o retorno sanitizado do Mac, que informou implantação
da SHA `0053d4f7ddf440ea4f234971480b687cd12a4975` no mesmo Worker com
`INGRESS_MODE=vpc`/binding `YCLOUD_INGRESS`, origem retirada e autoridade
pausada. Fetch/status no Acer confirmaram essa mesma SHA local/remota limpa.
Relatos do Mac foram tratados como referência; as verificações abaixo são
execuções próprias no equipamento.

### Ingresso e preservação

A mesma URL pública foi verificada pelo Acer. POST sem assinatura403;
evento sintético sem cliente, com espaços/Unicode e assinatura dos bytes
originais204; corpo alterado após assinar403. GET /ready, POST /ops/activate,
GET /docs e GET /webhooks/ycloud retornaram404 no Worker.

Status autenticado ao witness: chave antiga403, nova200, operador200.
Política completa igual à referência privada, autoridade pausada, duas
reservas e duas submissões históricas preservadas. Ready local confirmou
pausa/egress falso, mesma política e reserva mensal, tetoR$50 disponível.
Publicação v11,40 fatos, modo llm e digest conferiram. Nenhuma inferência,
reserva ou submissão de mensagem foi originada por estes testes.

### Recuperação própria e recursos

Com operação pausada, aplicou-se `systemctl kill --kill-whom=main
--signal=SIGKILL` separadamente a `livia-ycloud.service` e
`livia-tunnel.service`. Ambos voltaram ativos com novo PID por
Restart=on-failure; observou-se NRestarts=1. A verificação posterior e a
partida fria descrita adiante conservaram os dados.

Amostra própria com aplicação pausada: Windows4011MiB utilizáveis e639MiB
livres; guest1861MiB,513MiB usados,1348MiB disponíveis, swap1024MiB com0MiB
usados. Backend aproximadamente131MiB RSS e console52MiB RSS. Trata-se de
amostra ociosa, ainda sem medição de picos no atendimento autorizado.

### S4U e tarefa de boot

A tarefa inicialmente interativa não demonstrava início antes do login.
Criou-se um teste temporário S4U para a conta original. A primeira tentativa
sem elevação recebeu Acesso negado. Com UAC confirmado, a tarefa temporária
saiu0 e o probe Linux verificou backend pausado, duas reservas, painel e
acesso ao webhook público. Senha não foi armazenada.

O helper `Habilitar-Inicio-No-Boot.ps1` foi preparado para elevar somente
essa configuração. O primeiro acionamento recusou a tarefa porque o
Agendador devolveu o nome da conta sem o mesmo formato literal da identidade
Windows. A conta traduzida tinha o mesmo SID. Corrigidas as verificações de
propriedade nesse helper e em `Registrar-Inicio-Livia.ps1` para resolver
NTAccount em SID. A repetição elevada confirmou saída0.

O helper preservou XML anterior fora do Git, manteve ação/conta e definiu
S4U limitado na tarefa definitiva `RJStudio-Livia-Acer-WSL`, com gatilhos
de startup (atraso30s) e login. Os demais parâmetros da tarefa foram
preservados. A tarefa temporária de teste foi removida com elevação após
conferir descrição de posse e ausência de execução.

### Partida fria do WSL observada

Executados no guest dedicado, com dados já pausados:

```text
systemctl stop livia-console.service livia-ycloud.service livia-tunnel.service
Stop-ScheduledTask -TaskName RJStudio-Livia-Acer-WSL
wsl.exe --terminate Livia-Acer
wsl.exe --list --verbose
Start-ScheduledTask -TaskName RJStudio-Livia-Acer-WSL
```

A lista mostrou Livia-Acer Stopped antes da partida e Running depois da tarefa
S4U. Tarefa Running, resultado267009, dois gatilhos. Probe posterior ao
cold start saiu0, incluindo rede Linux/ingresso público. Testes públicos
403/204/404 e chaves403/200 foram repetidos e passaram. Comparação posterior
confirmou histórico/publicação idênticos e prefixos dos journals preservados.

A reexecução normal de `Registrar-Inicio-Livia.ps1` passou após a correção
de SID e conservou S4U/dois gatilhos. O teste valida partida do guest em
sessão não interativa nesta inicialização do host. O Windows ainda não foi
reiniciado neste checkpoint.

### Próximo passo físico e critério de prova

A referência sanitizada antes do reinício está nos outputs deste chat em
`Referencia-Antes-Reinicio-Windows.json`; a evidência completa fica no
Linux privado. LastBootUpTime anterior, UTC:
`2026-12-05T13:34:55.5000000Z`. Consultar origin para a SHA atual.

Depois do commit/push e CI deste checkpoint, solicitar ao proprietário que
salve o trabalho e reinicie o Acer pelo Windows. Aguardar cerca de dois
minutos na tela de entrada antes de fazer login na mesma conta e retornar
ao chat. Aguardar na tela é parte da observação humana, não substitui
evidência técnica. No retorno, faça as verificações abaixo.

- LastBootUpTime realmente diferente e tarefa executada pelo gatilho de boot;
- início dos serviços/conector e endpoint público antes do login, quando
  demonstrável pelos eventos/horários e por observação externa;
- pausa, mesma política/escopo/consumo/publicação/histórico;
- relógio verificado e recuperação da rede;
- recursos do equipamento.

Não declarar boot sem login ou24/7 a partir da partida fria do WSL.
A operação continua pausada nesta preparação. A liberação posterior deve
respeitar a decisão do proprietário, a allowlist atual e os controles
persistentes, conservando os resultados desconhecidos.

## Reinício real observado e isolamento do gatilho de boot — 05/12/2026

O proprietário reiniciou o Windows e confirmou que aguardou na tela de
entrada antes de entrar. LastBootUpTime mudou de
`2026-12-05T13:34:55.5000000Z` para
`2026-12-06T01:34:08.5000000Z` (05/12,22:34:08 no Acer).
Antes de qualquer comando Linux desta retomada, Livia-Acer já estava Running
e a tarefa definitiva estava Running. Os três serviços entraram em
active/running às22:35:54 locais, NRestarts=0. Dois processos wsl.exe
observados estavam na sessão Windows0, coerente com a execução S4U.

### Limite da prova e resultado do Agendador

O Windows registrou sessão interativa às01:34:17Z e explorer às01:34:25Z,
embora o proprietário tenha aguardado antes de entrar. Preparação automática
da sessão enquanto a tela permanece bloqueada é uma hipótese compatível
([ARSO da Microsoft](https://learn.microsoft.com/en-us/windows-server/security/windows-authentication/winlogon-automatic-restart-sign-on-arso)).
Não foi demonstrado que ARSO ocorreu neste equipamento. AutoAdminLogon
estava desabilitado, o que não resolve sozinho essa distinção. O histórico
Operational do Agendador estava desabilitado.

A tarefa tinha gatilhos de login e boot, atraso30s, IgnoreNew e uma instância.
LastRunUTC01:34:34Z, LastTaskResult2147946720 (`0x800710E0`),
mensagem original `O operador ou administrador recusou o pedido.`
Executou-se uma solicitação adicional controlada via COM Schedule.Service,
GetFolder/GetTask e Run(null), mantendo a instância já existente.
O pedido retornou sem nova instância e reproduziu o mesmo resultado,
atualizando LastRunUTC para01:45:12Z. Isso demonstra que o código pode
representar a recusa de uma segunda partida, sem falha da instância ativa.
É compatível com disputa dos dois gatilhos neste boot, mas os eventos
disponíveis não identificam conclusivamente o primeiro gatilho.

Corrigiu-se `Habilitar-Inicio-No-Boot.ps1` para registrar somente o gatilho
de startup com atraso30s, conservando S4U limitado, conta original,
ação de keepalive, IgnoreNew e demais parâmetros. O helper manteve suas
verificações de propriedade e backup. Também foi preservado fora do Git
o XML imediatamente anterior à retirada do gatilho de login.
Parser PowerShell passou. Execução real com UAC confirmado saiu0 e a
leitura posterior confirmou exatamente um BootTrigger/PT30S, S4U e
instância Running. Não se reiniciaram serviços para aplicar essa alteração.
O resultado antigo da tarefa persiste até nova partida e não é um novo erro.

### Testes próprios após o reinício

Executados no Acer nesta retomada, todos com saída0:

- `verify-public-cutover.py`, pelo Python da venv dedicada. Ingresso
  público sem assinatura403, evento sintético sem cliente assinado sobre
  bytes originais204, corpo adulterado403 e rotas administrativas404.
  Chave antiga403, nova200, operador200. Autoridade pausada, egress falso,
  mesma política, duas reservas e duas submissões históricas.
- `verify-post-restart-preservation.py`. História e publicação idênticas
  à referência privada, prefixos dos journals preservados.
- `verify-live-tunnel-metrics.py`. Quatro conexões HA.
- `verify-real-runtime.py`. Ready local autenticado, painel autenticado,
  rejeição sem autenticação/CSRF, leitura da conta do provider, publicação
  privada v11/40 fatos/llm, teto mensalR$50 e reserva acumulada preservada.
  Nenhum teste chamou o modelo ou submeteu mensagem.

`systemctl show` confirmou os três serviços ativos. `date -u +%s`
no guest e o epoch Windows concordaram no mesmo segundo nesta amostra.
`free -m`: guest1861MiB,606MiB usados,1254MiB disponíveis,
swap1024MiB sem uso. Windows510MiB livres na amostra posterior.
Isso não comprova estabilidade prolongada do relógio nem capacidade sob carga.

### Estado e próximo passo exato

Operação local e autoridade externa continuam pausadas. Nenhum consentimento,
bloqueio ou entrega desconhecida foi limpo. Não houve ativação nem envio pago.
O primeiro reinício real demonstrou retorno automático do conjunto, mas não
isola início pelo boot de início pelo login. Não declarar24/7 ou boot sem
dependência de login como concluídos.

Depois de publicar este checkpoint e conferir seu CI, salvar o trabalho e
reiniciar pelo Windows uma segunda vez, aguardando cerca de dois minutos
na tela de entrada. No retorno, antes de executar qualquer comando no guest:

```powershell
Get-CimInstance Win32_OperatingSystem | Select-Object LastBootUpTime
Get-ScheduledTask -TaskName RJStudio-Livia-Acer-WSL
Get-ScheduledTaskInfo -TaskName RJStudio-Livia-Acer-WSL
wsl.exe --list --verbose
```

Conferir que só há BootTrigger/PT30S, que o boot mudou e que Livia-Acer e
tarefa já estão Running. Então verificar início dos serviços e repetir os
probes públicos/privados sem inferência ou envio, conservando a pausa.
A ausência de LogonTrigger torna essa próxima prova independente do disparo
de login, mesmo se o Windows preparar uma sessão automaticamente.
Referências sanitizadas locais em outputs:
`Resultado-Primeiro-Reinicio-Windows.json` e
`Referencia-Segundo-Reinicio-Windows.json`.

## Segundo reinício real com somente BootTrigger — 05/12/2026

O proprietário informou novo reinício. A observação inicial desta retomada
foi feita antes de qualquer comando que executasse algo no guest.
LastBootUpTime mudou da referência `2026-12-06T01:34:08.5000000Z` para
`2026-12-06T01:56:01.5000000Z` (05/12,22:56:01 no Acer).

### Prova própria da partida automática

Executados primeiro no Windows:

```powershell
Get-CimInstance Win32_OperatingSystem
Get-ScheduledTask -TaskName RJStudio-Livia-Acer-WSL
Get-ScheduledTaskInfo -TaskName RJStudio-Livia-Acer-WSL
Get-CimInstance Win32_Process -Filter "Name='wsl.exe'"
wsl.exe --list --verbose
```

Às01:59:56Z a tarefa já estava Running, principal S4U, exatamente um
MSFT_TaskBootTrigger com Delay PT30S, sem LogonTrigger. LastRunUTC
01:56:56Z, resultado267009 (`0x00041301`, tarefa em execução).
Dois processos wsl.exe já existentes estavam na sessão Windows0.
A lista mostrou Livia-Acer Running, versão2. Nenhum Start-ScheduledTask,
launcher, comando guest ou reinício manual dos serviços foi executado antes
dessa observação. O erro anterior0x800710E0 não apareceu nesta leitura.

Depois dessa coleta, `systemctl show` confirmou livia-ycloud,
livia-console e livia-tunnel active/running, NRestarts=0, início às
22:57:46 locais, anterior às verificações. Fetch/status/rev-parse
confirmaram origin correto, branch exclusiva autorizada, Windows e guest
limpos na SHA `52a16326919b12cb1083303255cf0b5c339888fe`.

A partida pelo gatilho de boot está comprovada nesta configuração e neste
reinício real. O gatilho de login não participa da configuração.
Não foi medido separadamente o instante em que o proprietário desbloqueou
a tela, nem se afirma ausência de uma sessão preparada automaticamente
pelo Windows. A prova é de partida automática pelo BootTrigger em S4U.

### Verificações próprias após a partida

Pelo Python da venv dedicada, executaram-se novamente, todos com saída0:

- `verify-public-cutover.py`: sem assinatura403, bytes originais assinados
  de evento sintético sem cliente204, corpo adulterado403, rotas
  administrativas públicas404. Chaves antiga403/nova200/operador200.
- `verify-post-restart-preservation.py`: histórico e publicação iguais à
  referência privada e prefixos dos journals preservados.
- `verify-live-tunnel-metrics.py`: quatro conexões HA.
- `verify-real-runtime.py`: backend/painel autenticados, proteção de
  autenticação/CSRF, leitura de conta do provider e orçamento preservados.

Política e escopo inalterados, pausa local/externa, egress falso, duas
reservas e duas submissões históricas. Publicação privada v11,40 fatos,
response_mode=llm, tetoR$50 e reserva acumulada preservados.
Nenhuma inferência, mensagem real ou contratação foi feita.

`date -u +%s` e epoch Windows concordaram no segundo1796522423.
`free -m`: guest1861MiB,595MiB usados,1265MiB disponíveis,
swap1024MiB sem uso. Windows314MiB livres na observação inicial.
É uma amostra pausada, sem comprovação de picos ou estabilidade prolongada.

### Checkpoint e próximo passo

Evidência sanitizada em outputs deste chat:
`Resultado-Segundo-Reinicio-Windows.json`. Os dados privados continuam
fora do Git. Não houve alteração de código, tarefa ou serviços nesta
retomada. Somente documentação da prova e metadados sanitizados foram
preparados para publicação normal na branch autorizada.

A etapa de partida automática pelo boot está validada. Docker continua
dispensado pelo plano YCloud atual. O corte público permanece apontando
ao Acer, com a chave anterior do Mac recusada e operação pausada.
AUD-01 permanece tecnicamente aberto com o aceite residual já registrado.

Próximo passo exato após publicar e conferir o CI desta SHA: manter a
pausa e apresentar ao proprietário o resultado desta validação. A liberação
de atendimento depende da decisão operacional do proprietário e dos
controles vigentes de consentimento/janela/allowlist, sem limpar bloqueios
ou reenviar resultados desconhecidos. Antes de liberar, conferir novamente
a origem Mac e o witness para impedir dois emissores.
Recuperação prolongada de rede/relógio, capacidade sob carga e operação24/7
continuam sem comprovação completa. Nenhum terceiro reboot é necessário
para repetir a prova já obtida.

## Teste real no Acer, entrega única confirmada — 05/12/2026

O proprietário pediu explicitamente avançar ao teste real e confirmou acesso
ao único contato já autorizado. Isso autorizou uma geração de IA e uma
resposta real nesse escopo. Não se ampliou allowlist nem se alterou política,
personalidade, bloqueios ou revogações.

Fetch/status/rev-parse confirmaram origin correto, branch autorizada exclusiva
e Windows/guest na SHA `17328ce34d39c2f7a11737b9ffb66826ae9361d4`.
Preflight próprio verificou pausa local/externa, política contínua válida,
tetoR$50 disponível, publicação v11/40 fatos/llm e conta YCloud em leitura.
SQLite somente leitura mostrou duas entregas delivered, dois processamentos
completed, nenhuma geração pendente e nenhuma entrega ambígua.
O probe público voltou a verificar assinatura403/204/403, rotas404,
chave retirada do Mac403 e credenciais vigentes200.

### Falha do acompanhamento e correção pontual

Um primeiro auxiliar lançado com nohup não permaneceu em execução e não
produziu sinal de prontidão. A causa do seu encerramento não foi isolada.
Confirmou-se então pausa local/externa e contadores ainda2/2. A execução
efetiva usou uma sessão persistente do terminal, com finally de pausa e
prazo de cinco minutos.

O acompanhamento local interpretava `/ready.paused` como pausa durável.
Esse campo é derivado de `not store.active()`, que também fica verdadeiro
durante a reserva ainda não resolvida de uma chamada normal ao modelo.
O acompanhamento encerrou cedo e enviou POST /ops/pause enquanto a
resposta ainda era gerada. O proprietário relatou não ter recebido.
Essa falha foi do auxiliar operacional deste chat, sem alteração no código
da aplicação. A reserva foi mantida.

A leitura posterior provou terceira geração completed e uma resposta pending,
attempt_count=0, zero linhas em delivery_attempts, provider_message_id ausente
e submission_started_at/first_submission_at/accepted_at ausentes.
Contato/canal correspondiam ao escopo já autorizado. Não havia outra
geração pendente. Witness tinha models3/submissions2. Portanto a resposta
não havia sido submetida, sem resultado de envio ambíguo a rearmar.

Retirou-se do auxiliar a inferência incorreta sobre ready.paused.
Um auxiliar separado, com essas pré-condições verificadas novamente, liberou
somente a resposta existente via POST /ops/activate. Não se pediu nova
mensagem ao proprietário e não se fez outra geração. Ao observar o estado
de submissão, o finally executou POST /ops/pause e verificou o witness.

### Resultado comprovado

O YCloud confirmou delivered. SQLite registrou exatamente uma tentativa e
uma linha em delivery_attempts, com ID do provedor presente. O proprietário
confirmou no chat que recebeu a resposta. Totais locais/externos passaram
de duas para três reservas de modelo e de duas para três submissões.
A recuperação acrescentou zero chamadas ao modelo.

Reserva conservadora mensal adicional937320microBRL, aproximadamenteR$0,94.
Esse valor é reserva do controle, não cobrança efetiva comprovada.
TetoR$50, política e publicação v11 foram preservados. Estado final:
três processamentos completed, três entregas delivered, nenhum pending,
nenhuma chamada não resolvida, pausa local/externa e egress falso.

### Execuções e evidência

Auxiliares locais em work deste chat, chamados com o Python da venv dedicada:
`preflight-live-test.py`, `verify-public-cutover.py`,
`run-one-live-test.py`, `pause-and-check-live-test.py`,
`inspect-live-progress.py`, `inspect-pending-test-response.py` e
`deliver-existing-test-response.py`. O preflight leu /ready, POST /ops/test,
status autenticado do witness e SQLite em modo ro. Os únicos comandos
de controle operacional foram POST /ops/activate e POST /ops/pause.
A primeira execução foi preservada no resultado, sem apagar sua falha.

Evidência sanitizada em outputs:
`Teste-Real-Acer-Primeira-Observacao.json` e
`Teste-Real-Acer-Concluido.json`. Não publicar mensagens, resposta, número,
ID de mensagem, bancos, runtime.json ou logs privados. Este checkpoint
altera somente documentação pública. Conferir o CI da SHA publicada.

### Estado e próximo passo exato

O teste real de uma resposta no Acer está concluído e confirmado pelo dono.
A Lívia voltou à pausa ao terminar, conforme o escopo combinado.
Não repetir o teste, não reenviar a resposta já delivered e não renovar
contadores. A próxima decisão do proprietário é a liberação de atendimento
contínuo no escopo atual. Até essa decisão, manter a pausa.
Se houver liberação, consultar /ready e status do witness, confirmar política,
orçamento, ausência de pendências e exclusividade do emissor antes de ativar.
Capacidade sob carga e estabilidade24/7 continuam sem comprovação completa.
AUD-01 conserva o aceite residual já registrado e permanece tecnicamente aberto.

## Atualização de conciliação e tokens — 06/12/2026

Estado operacional atual e merge das evoluções Acer/Mac registrados em
[handoff Acer](YCLOUD-USAGE-SETTLEMENT-ACER.md). O estado ativo/pausado e os
contadores históricos acima devem ser confrontados com essa manutenção.
