# Handoff — YCloud live

- Origin: https://github.com/zazacknazzo/rj-studio-ai.git
- Baseline exata: `973401786e1c72400877a69b25b58240c3f001a3`, igual a
  `origin/codex/waha-operations-20261202` na entrada.
- Branch autorizada: `codex/ycloud-live-20261205`.
- Escritor exclusivo: este chat no Mac, confirmado pelo proprietário em 05/12/2026.
  A posse é humana; este documento não é lock. Não editar a branch operacional
  do Acer, descartar WIP, reescrever histórico ou fazer merge na main.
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
