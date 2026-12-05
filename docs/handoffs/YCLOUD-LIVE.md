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
