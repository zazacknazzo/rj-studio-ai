# Telnyx live — continuação da fase 1

## Fonte, escopo e baseline

Missão humana de 27/11/2026: conversar com a Lívia pela Telnyx, preservando
OpenAI real, KB, histórico/contexto, grounding, handoff e controles de envio.
Fase 2 somente após múltiplos turnos reais. Participante inicial único, conta
existente preservada e nenhum merge na main.

Esta execução é a única escritora da nova branch `codex/telnyx-live-20261127`.
Worktree isolado; não alterou checkouts, configuração, imagens ou volumes WAHA.
Origin conferido: `https://github.com/zazacknazzo/rj-studio-ai.git`.

Refs obtidas por fetch antes da escolha:

| Branch | SHA conferida |
| --- | --- |
| telnyx-coexistence-13-readiness | `392637c95e8b4143054ae539e71f6f903559c742` |
| telnyx-g0-smoke-staging | `65abbe6ce74a850fd8558b3a0b385a5caf2a18b5` |
| livia-private-operations-20261126 | `00aca1067f0bcd21ba88d969d18b062eec98eae7` |
| waha-open-inbound — baseline escolhida | `966d684a5e689e0b0f96e64d65627d06e6bf5a03` |
| main | `af1c9eb862a4180ca6b9e537349e4f8abaa2bb29` |

G0 é ancestral da baseline (0 commits exclusivos de G0; 20 adicionais na baseline).
Assim as melhorias de pareamento, identidade, preservação do perfil e controles
WAHA já estão presentes; não foi necessário cherry-pick ou merge entre branches.

## Resultado da auditoria inicial

| Área | Implementado e coberto offline | Ainda não comprovado/implementado operacionalmente |
| --- | --- | --- |
| Assinatura e ingresso | Ed25519 sobre bytes brutos, timestamp/escopo, streaming limitado, persistência antes do ACK | Chave e callbacks Telnyx reais no deploy |
| Mensagens e operação | Inbound, echo humano, edit/revoke, deduplicação, pausa/revisão | Formatos reais e operação assistida |
| Lifecycle | Binding WABA/canal/organização/perfil; disconnect/offboard bloqueiam; reconnect exige verificação | Onboarding, elegibilidade, sincronização e ativação reais |
| Envio | UUID estável, request determinístico/HMAC, markers atômicos, gates de janela/consentimento/handoff, unknown sem retry | Transporte e composição Telnyx live seguros |
| Recibos | Correlação antecipada, monotonicidade e conflito | Recebimento/entrega no aparelho e múltiplos turnos |
| Recovery | Laboratório T13 e quarentena estrutural | AUD-01/AR-02 continuam abertos; autoridade/testemunha independentes não comprovadas |
| Inteligência | Pipeline canônico OpenAI, persona, KB, contexto, grounding e handoff presentes na baseline | Conversa Telnyx real e continuidade após troca de provedor |
| Troca de provedor | Seleção/filtros por provider no executor existente | Exclusão global WAHA/Telnyx antes de ligar o segundo runtime |

`Settings.whatsapp_provider` ainda admite apenas Twilio/Meta. `OfflineTelnyxASGI`
é laboratório e mantém generation=false/egress=false/quarantined=true.
O sender Telnyx exige exchange interceptado. Não montar essa composição em um
endpoint comercial nem remover quarentena para obter um teste verde.
A issue #11 foi relida no GitHub: o aceite T13 continua SOMENTE OFFLINE.

## Conta real — bloqueio externo observado

Login autenticado concluído pelo proprietário após MFA. Em Messaging Suite →
WhatsApp Messaging, Business Accounts e Hosted Embedded Signups retornaram:
“This feature is not permitted at this account level.”

As listas exibiam fallback vazio acompanhado do erro. Isso **não prova** ausência
de WABA/números: a consulta foi negada. Account Levels mostrava email verificado,
verificações iniciais e de caso de uso pendentes, além de outros requisitos
pendentes para níveis superiores.

O fluxo Connect with GitHub retornou à Telnyx sem uma tela adicional de concessão
observada. Passou por Verification in Progress e, após atualização da página,
**Pending Review**, com prazo informado **24–48 horas**. Não houve pagamento,
compra de número, alteração de credencial, criação de WABA/signup, conexão Meta,
configuração de webhook ou envio Telnyx. Não prometer que a avaliação aprovada
desbloqueará WhatsApp sem conferir novamente as permissões efetivas.

Não havia chave nem binding Telnyx disponíveis ao diagnóstico no novo checkout.
As configurações privadas operacionais inspecionadas tinham OpenAI configurado;
nenhum valor de segredo foi exibido. Não copiar dados de clientes para este repo.

## WAHA preservado

Inspeção somente leitura do ambiente existente confirmou sessão WORKING,
connected_secondary=true, OpenAI configurado e executores em execução.
O backend retornou 503 com egress=false e
`private_test_paused_or_exhausted`; cinco chamadas reservadas e quatro intenções.
Não se atribuiu recebimento/entrega a esses contadores, nem se renovaram prazo,
limites ou escopo. A audiência existente era all_direct; a missão Telnyx começa
com participante único, sem herdar automaticamente essa audiência.

## Novo diagnóstico executável

`src/rj_studio_ai/telnyx_preflight.py` é um comando backend separado. Não muda
main/factories/geração/persistência nem concede autorização de envio.

```sh
python -m rj_studio_ai.telnyx_preflight --env-file .env.telnyx
python -m rj_studio_ai.telnyx_preflight --env-file .env.telnyx --live
python -m rj_studio_ai.telnyx_preflight --env-file .env.telnyx --live --tech-provider
```

Use venv instalado e `PYTHONPATH=src` se a instalação editável não apontar a este
checkout. Segredos vêm somente do ambiente ou arquivo privado 0600 ignorado pelo
Git; nunca de argumentos de CLI. Sem --live não há HTTP. Com --live são GETs
fixos para business_accounts/phone_numbers e, opcionalmente, foreign_apps.
Sem retries, redirects ou proxies/netrc de ambiente; TLS permanece validado;
resposta limitada a 1MiB e timeouts connect/read de 5/10s.

Saída contém classificações fixas e contagens, não payloads, números, nomes,
tokens ou mensagens de erro remotas. Falta de permissão, rede ou metadados de
paginação jamais vira lista vazia saudável. A comparação é de WABA/número;
perfil fica not_verified porque a listagem oficial não documenta esse campo.
App link observado não comprova que seja o app desejado/aprovado para o produto.
`egress_authorized` é sempre false; exit 0 significa diagnóstico executado,
não conexão pronta nem autorização de envio.

## Validação desta execução

- Antes de editar: 30 testes sender integration/private test passaram em 39,52s.
- Novo diagnóstico: 25 testes passaram em 0,55s sob o runner sem credenciais/rede.
- Ruff check e format (408 arquivos), pip check e diff check passaram antes dos
  documentos finais. O diagnóstico real local classificou credential_missing
  e não fez HTTP à API Telnyx. A inspeção da conta foi pelo portal autenticado.
- Integral própria: **2406 PASS, 0 failures/errors/skips, 328,87s** pelo runner
  saneado. Excluído o arquivo `test_waha_cloudflare_integration.py`, que depende
  do workerd/loopback e roda no job separado do CI. Não são 25+30+2406 testes:
  os lotes focais se sobrepõem à integral.
- Checks finais: Ruff check/format (409 arquivos), compileall, pip check e
  diff check PASS. Gitleaks 8.30.1 Darwin arm64 teve checksum oficial verificado;
  árvore com três falsos positivos históricos triados, nenhum novo; range
  baseline..`6408fed` com zero findings. A primeira triagem recebeu caminhos
  absolutos incompatíveis com o validador; scan repetido na raiz exportada com
  caminhos relativos e a triagem existente passou, sem alterar allowlist.
- Código publicado em `6408fed57aa84c7686d241ce5ae996d1653491c5`, SHA no
  origin conferida; main permanece na SHA acima. [PR #16](https://github.com/zazacknazzo/rj-studio-ai/pull/16)
  em rascunho, base `codex/waha-open-inbound`, sem merge.
- [CI do código](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/46074046586)
  disparada para a SHA exata acima: job cloudflare-fixtures success observado;
  job offline ainda em andamento no momento deste registro. O resultado da
  própria SHA documental posterior deve ser consultado no PR; não inferir CI
  completa deste registro parcial.
- A primeira tentativa de lançar a integral falhou no argparse antes de pytest:
  faltava `--` antes das opções pytest. Corrigida a invocação; log preservado.

## Próxima ação exata

1. Fetch/status/branch e SHA remota; conferir este handoff e reproduzir o lote
   `tests/test_telnyx_preflight.py` pelo runner `scripts/check_telnyx_offline.py`.
2. Após decisão da Telnyx, abrir Account Levels e as páginas WhatsApp novamente.
   Se ainda negadas, resolver habilitação externa; contratação exige proprietário.
3. Provisionar credencial existente no backend por canal privado, conferir chave
   pública/organização e executar diagnóstico --live. Não criar nova chave pelo
   browser sem a aprovação aplicável a nova credencial/acesso.
4. Verificar que a conta do número usa WhatsApp Business App e elegibilidade Meta.
   Usar Add Account → Enable WhatsApp Business App coexistence. **Add Number é
   fluxo padrão**, não Coexistence. Não apagar conta nem desregistrar número.
   Onboarding desvincula companions; coordenar explicitamente o efeito no WAHA
   antes de confirmar a conexão e obter a confirmação do proprietário no telefone.
5. Concluir composição Telnyx operacional com segurança de restauração,
   exclusão entre provedores, allowlist e controles. Validação local não remove
   os gates externos. Revalidar janela/consentimento a cada envio; fora da janela,
   template aprovado quando aplicável, sem fallback inventado.
6. Só declarar fase 1 concluída após inbound assinado, OpenAI real, resposta
   persistida, acceptance, recibo de entrega e múltiplos turnos reais do participante,
   com negativos de replay/self/echo/pausa/unknown e restart. Depois fase 2.

## Fontes oficiais consultadas em 27/11/2026

- [Telnyx quickstart](https://developers.telnyx.com/docs/messaging/whatsapp/quickstart).
- [Telnyx Coexistence](https://developers.telnyx.com/docs/messaging/whatsapp/coexistence):
  caminho correto, sincronização ativa e companions.
- [Telnyx Tech Provider](https://developers.telnyx.com/docs/messaging/whatsapp/embedded-signup/tech-provider):
  app aprovado, vínculo/solution ID e hosted signup com signup_type=coexistence.
- [Listar WABAs](https://developers.telnyx.com/api-reference/whatsapp-business-accounts/list-whatsapp-business-accounts)
  e [números](https://developers.telnyx.com/api-reference/whatsapp-phone-numbers/list-whatsapp-phone-numbers).
- [Account Upgrade](https://developers.telnyx.com/docs/account-setup/account-upgrade).
- [Meta Coexistence](https://developers.facebook.com/documentation/business-messaging/whatsapp/embedded-signup/onboarding-business-app-users):
  requisitos, efeitos nos companions e janela Cloud API separada do app.

Há uma página antiga de suporte Telnyx que orienta apagar conta/não aceita BYON;
ela conflita com o quickstart/guia Coexistence atuais. Não seguir essa orientação
destrutiva para o número existente. A elegibilidade real permanece gate externo.

## Retomada de 29/11/2026

Missão humana renovada nesta data; branch exclusiva mantida. Fetch conferiu
baseline local/remota `fb985d7d07d1f3f4268fdf443a7d770c7c4f061f`, sem divergência
ou WIP nesse checkout. Inspeção de todos os worktrees encontrou somente um
`docs/specs/B4.md` não rastreado no checkout B4: documento cancelado, datado de
22/11, preservado sem alterações. Nenhum código local mais recente foi perdido.
Main remota conferida em `af1c9eb862a4180ca6b9e537349e4f8abaa2bb29`.
PR #16 continuava draft/open; os dois jobs da baseline estão SUCCESS, conferidos
no GitHub, não atribuídos às alterações desta retomada.

### Autorização atual e identidade

A resposta humana posterior identificou o canal privadamente e autorizou
responder a qualquer pessoa que iniciar uma conversa direta com ele, substituindo
o participante único. Sem disparos nem merge. Esse canal é o contato principal
publicado no Knowledge. Não reutilizar a guarda de número secundário/CLI WAHA
para fingir ativação Telnyx. Configurações WAHA locais inspecionadas apontam para
outros canais; não foram alteradas. A porta local 8001 não estava acessível.

### Estado externo observado, não inferido

- Portal Telnyx autenticado e atualizado: **Pretrial / Pending Review**, com
  prazo exibido de 24–48h. Retry de Business Accounts retornou negação por nível
  da conta. Isso não prova ausência de WABAs.
- API Keys exibiu **No results found**. Public Key retornou negação por nível
  da conta; seu fallback No key found não comprova ausência de chave.
- Meta: o canal solicitado aparece conectado no portfólio correto, com **zero
  parceiros atribuídos** e nenhuma conta vinculada listada. Outro portfólio
  aberto não tinha contas WhatsApp. O status conectado ao portfólio não comprova
  Coexistence Telnyx, `is_on_biz_app` ou `coexistence_state=active`.
- Nenhuma credencial Telnyx foi encontrada nos arquivos privados operacionais
  inspecionados nem no ambiente do processo. OpenAI existente foi utilizada sem
  imprimir/copiar sua chave para artefatos. Busca de plugin Telnyx não retornou
  resultado. Não houve criação de chave, WABA, compra, concessão de acesso,
  alteração de webhook ou envio WhatsApp.

### Avanço técnico

Implementado `telnyx_live_transport.py`: transporte HTTP explícito do request
assinado existente. Endpoint fixo, bytes/Idempotency-Key preservados, TLS
verificado sem configuração de ambiente, sem retries/redirects/proxy, leitura
limitada e deadline total. Credencial somente por construção explícita, oculta
no repr. O protocolo do sender agora permite exchange explícito; alias antigo
preservado. Não há wiring no main, factory offline ou worker. A quarentena
continua estrutural; signer não é permissão de envio.

Isso fecha a ausência da biblioteca de transporte. **Não fecha** composição
operacional, autoridade/ledger/fence/release AUD-01/AR-02, exclusão global de
provedores, captura/revogação de consentimento nem ativação de canal real.
Esses itens continuam obrigatórios antes de montar o transporte em operação.
Spec: [fatia autorizada](../specs/V1-telnyx-live-transport.md).

### Evidência de inteligência preservada

Persona, grounding, contrato OpenAI e Knowledge têm os mesmos SHA256 da baseline
e do runtime anterior, conferidos antes do teste. Nenhuma mudança de comportamento
nesses componentes. Teste sintético isolado do núcleo canônico realizou **3 chamadas
OpenAI reais** com credencial existente, mesmo modelo/LOW/1024, sem WhatsApp.
Histórico fornecido ao modelo: 0, 2 e 4 turnos anteriores. Pergunta de continuação
sobre cabelo longo manteve o assunto progressiva; preços e horários aprovados
foram renderizados literalmente. Sem handoff nem falha nesse pequeno smoke.
A tabela de preços completa se repetiu na continuação; registrado, sem ajuste.

Uso observado: **9.879 input + 396 output = 10.275 tokens**. Latências do modelo:
**5.683 / 3.407 / 3.713 ms**. Custo monetário permanece desconhecido/null sem
tabela atual e reconciliação de cobrança. Visibilidade de entregas foi simulada
somente no DB sintético (`accepted_legacy`); não houve Provider Acceptance ou
recibo WhatsApp real. Não usar esses tempos como latência Telnyx/E2E.
Decisões estruturadas, contexto, respostas sintéticas e métricas ficam em evidência
privada fora do Git, sem resposta bruta do provedor ou reasoning.

### Validação e limites

502 testes focados Telnyx passaram; outros 248 de composição/inteligência/pausa
passaram. Integral da baseline: **2406 PASS em 246,11s**, sem o arquivo workerd
que roda em job separado. Esses lotes se sobrepõem; não somar como testes únicos.
Primeiro lote do transporte: 163 PASS e três erros de setup por imports de
fixtures ausentes, corrigidos; reexecução do arquivo do store: 3 PASS em 3,75s.
Ruff inicial apontou três linhas longas, corrigidas pelo formatador. Ruff check,
format (413 arquivos), pip check e diff check passaram. Integral do estado final
e scanner são registrados no checkpoint posterior.

**Ainda não há ambiente conversacional Telnyx disponível.** Canal-alvo não é
número de teste Telnyx validado. Não entregar comandos start/resume fictícios.
`scripts/livia-test` controla WAHA e não deve ser apresentado como controle Telnyx.
Nenhum sender/worker Telnyx foi iniciado; não há operação Telnyx a pausar/encerrar.

### Próxima ação exata

1. Fetch/status e este handoff; reproduzir pelo runner sem credenciais:
   `python scripts/check_telnyx_offline.py --python /caminho/venv/bin/python --output /novo/diretorio/privado -- tests/test_telnyx_live_transport.py tests/test_telnyx_live_transport_store.py tests/test_telnyx_asgi_egress.py`.
2. Conferir decisão/habilitação efetiva na conta Telnyx. A revisão externa não
   pode ser resolvida por edição de código nem retirada de quarentena. Se ainda
   negada, o proprietário precisa resolver a habilitação com Telnyx. Não afirmar
   que aprovação de Trial necessariamente libera WhatsApp/todos os remetentes.
3. Só após acesso efetivo: obter credencial existente por canal privado, chave
   pública confiável e bindings; executar preflight --live. Se uma chave nova for
   necessária, tratar a concessão de acesso na ação concreta, sem gerar agora.
4. Provar Coexistence e ciclo active do canal solicitado, mapping do profile e
   WABA/settings/account_update, webhooks, assinatura raw e ACK real. Preservar
   Business App e coordenar efeito em companions. Não comprar/desregistrar número.
5. Completar composição operacional com autoridade/fences/ledger atuais, controle
   de provedor e consentimento, janela/limites/revogação/pausa/restart, e CLIs
   autenticados utilizáveis. Não plugar transporte diretamente no laboratório.
6. Validar conversa WhatsApp real com múltiplos turnos e recibos; só então
   publicar instruções funcionais para iniciar/pausar/retomar/encerrar Lívia.

### Checkpoint final local da retomada

Integral do estado final: **2440 PASS, zero falhas/erros/skips, 258,63s**, pelo
runner saneado com `--ignore=tests/test_waha_cloudflare_integration.py`. São
34 novos testes além da baseline; não somar lotes sobrepostos. O arquivo de
workerd permanece no job CI separado; não foi reexecutado localmente.
Ruff check/format (413 arquivos), pip check e diff check PASS. Gitleaks 8.30.1:
archive e binário conferidos contra o checksum já verificado; árvore das nove
alterações sem findings. Persona/Knowledge/grounding/contrato OpenAI novamente
comparados byte a byte à baseline, sem diferenças. Arquivos privados de saída
0600 em diretório 0700; verificada ausência da credencial OpenAI existente.
Primeira checagem auxiliar usou Python do sistema sem python-dotenv e falhou
antes de ler dados; reexecutada com o venv correto e PASS.

Publicação somente na branch autorizada. SHA remota e CI da publicação devem ser
consultadas no PR #16; o valor deste próprio commit não é previsto neste arquivo.
O aceite da missão continua **incompleto**, com bloqueio externo observado e
composição operacional pendente. Nenhuma alegação de conversa/entrega Telnyx.
