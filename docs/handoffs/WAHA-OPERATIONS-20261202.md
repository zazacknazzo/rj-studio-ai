# Handoff — Console e operação WAHA

- Repository/origin: `github.com/zazacknazzo/rj-studio-ai`.
- Exact approved baseline: `46504b0f92eef0359d1ced5be9f7217d18b98c19`, fetched
  again before publication; remote Telnyx baseline unchanged.
- Authorized branch: `codex/waha-operations-20261202`.
- Scope: mission of 02/12; real WAHA operations, existing pipeline, responsive
  authenticated console, Knowledge/personality versioning, Tally proposals,
  conversation observation/feedback and scoped supervised commercial exception.
- Prohibitions: no main merge, unsolicited/bulk messages, raw secrets/Customer
  data in Git, invented facts, reset usage or automatic window renewal.
- Exclusive writer: new isolated checkout/branch for this mission, owner
  authorization to execute; no other writer/sub-agent used. This file is not a lock.
- Last remote SHA actually verified: `ff1a15ce92ee3b013316601d5bb57ff0d1d35059`
  (implementation checkpoint, after normal push). Provider checkpoint:
  `8a3ceeab75f744344b319311c64a77226d270d8d`. Query origin for later documentation
  commits; do not predict a commit's own hash.

## Checkpoints

| CP | Work completed / WIP / pending | Tests actually run / failures | Remote SHA verified |
| --- | --- | --- | --- |
| Baseline | Existing private runtime recovered with records intact; official pinned WEBJS updated | 45 focused tests; actual vendor callback build fixtures passed | `46504b0f92eef0359d1ced5be9f7217d18b98c19` |
| Console | Loopback admin, authenticated QR, identity/mode/controls, persistent scopes, immutable Knowledge and live context, feedback/traces, batching/manual pause | Full release suite 2,474 passed, no failures/skips, 220.09s; Ruff check/format, compileall, pip check, JS syntax and diff check passed | Same baseline before publication |
| Safety | Scoped ADR 0024 exception, emergency expiry, cumulative budgets, preserved revocations/history; reviewed handoff release and causal reconciliation UI | 27 focused lifecycle/console/runtime tests passed; migration downgrade refuses before any destructive change | Same baseline before publication |
| Provider integration | Real business pairing and identity verified; Customer question reached canonical store, generated once and delivered by WAHA | Real delivered ACK, one submission attempt, no status conflict, model latency 4,984ms; owner confirmed receipt | Same baseline before publication |
| Continuity | Owner tested the same Conversation with hair length; reply selected only the approved long-hair progressiva cell, R$ 250,00 | Real delivered ACK, one attempt, no conflict, model latency 3,909ms; owner confirmed the correct amount | Same baseline before publication |
| Diagnosis | Own empty `protocol` event falsely triggered manual pause during first generation; control-event filter fixed and deployed | 84 focused regressions passed; removed only the proven false pause via revision-guarded ops; old suppressed inbound was never replayed | Same baseline before publication |
| External fixtures | Existing Cloudflare authority implementation retained | 15 Node/Worker tests and 20 Python/workerd integration tests passed locally | Same baseline before publication |
| Security | Public tree scanned; no live state or credentials staged | Gitleaks: only three unchanged baseline false positives accepted by existing checker; pip-audit: no known vulnerabilities, no skipped packages | Same baseline before publication |
| Publication | Provider and implementation committed and pushed to the authorized branch only | Remote queried after each push; main and baseline remained unchanged | `ff1a15ce92ee3b013316601d5bb57ff0d1d35059` |

The complete local suite ran on macOS / Python 3.14. Separate workerd fixtures
use loopback. The offline harness blocked external provider calls. GitHub CI
runs Python 3.12 with kernel network isolation for its main suite; inspect the
current PR checks separately, rather than treating local checks as that evidence.

## Runtime and operator delivery

The private source configuration and previous profiles/databases were preserved.
The console selects its current root through the private `settings.runtime`
record; do not hardcode a scope path from another run. Same-account mode changes
copy sealed history and preserve cumulative reservations/intents/revocations;
another account receives isolated history. Old companion profile was preserved,
and the salon business account uses its separately paired profile.

Console: `http://127.0.0.1:8765`; WAHA and backend are private loopback services.
The owner receives a local Mac launcher and instructions outside Git. QR/auth
data, Tally export, Knowledge database and live traces are deliberately private.
The owner approved draft v3; explicit fact approvals produced publication v4
with 40 facts (original 22 retained plus 18 confirmed availability facts).

The observed commercial window was authorized on 02/12/2026 until **16:54:40
America/Sao_Paulo**, with no renewal by reconnect/restart/deploy. An observation
at 16:23 showed 7 accumulated model reservations and 5 accumulated intents,
including preserved historical usage. Query the current authenticated status
before reporting remaining quota. Reservations are conservative estimates using
the project's versioned rates; actual OpenAI billing was not reconciled.
After the continuity test, authenticated status showed 9 accumulated calls,
7 intents, 508,219 microusd reserved, no unresolved model call, and 3 delivered
responses in the business scope, each with one attempt and no status conflict.

Desktop and 390×844 mobile were inspected using the real authenticated UI;
document width matched viewport. Delivered response, facts/intents and v4 were
visible in the conversation. No simulated chat UI was added. Polling preserves
expanded response details and reading position.

## Risks and limitations

- AUD-01/AR-02 remain open: restoring database, journal and ledger together can
  lose revocations, consumption and submission history. The owner's specific
  risk acceptance authorizes only ADR 0024's temporary supervised exception.
- The exception does not establish independent administrative custody, SaaS
  readiness or unrestricted production release. No main merge was performed.
- Manual replies should be preceded by a conversation pause: provider echoes
  can be absent. A confirmed own delivery ID is required to clear an early echo
  pause; ordinary global resume never clears manual conversation pauses.
- Unknown outcomes are never retried. The UI can reconcile only an original
  causally witnessed acceptance against matching provider evidence; no receipt
  stays blocked. It searches only the latest 100 messages in the selected chat.
- No calendar reservation, unsupported photo analysis or pending technical
  information is claimed. Factual output still uses the trusted renderer, with
  exact approved table-cell selection where safe; free factual paraphrase is
  intentionally unproven. Broad live objection/booking quality is not implied
  by this small live smoke test.

## Exact next action

User direction at publication: finish publishing only; another agent will finish
the remaining work. Writing ownership is relinquished after the final normal
push. Do not repeat live activation or renew the existing authorization.

PR: <https://github.com/zazacknazzo/rj-studio-ai/pull/17>, draft against the
verified Telnyx baseline, no main merge. Implementation/documentation checkpoint
`f2319429d775dd7b4acf4b65ef789523b2812235` was pushed and verified. Its CI run
`46952251488` found the newly catalogued
[ws advisory GHSA-37g9-w4hg-h9qr](https://github.com/advisories/GHSA-37g9-w4hg-h9qr)
in the authority fixture dependencies. The follow-up pins transitive `ws` to
8.23.1 without downgrading Miniflare/Wrangler or weakening the audit. After that
pin, `npm audit --audit-level=low` reported zero vulnerabilities and all 15
Node/Worker tests passed again. The earlier 20 Python/workerd integration passes
precede this dependency pin; inspect the follow-up CI for current Linux evidence.

Remaining for the next agent: check the latest PR CI jobs, complete any final UI
inspection interrupted by the user's handoff, and finalize user-facing evidence
files if useful. The Mac launcher and ZIP are in the task's private outputs;
they were compiled, ad-hoc signed, integrity-checked and opened an authenticated
Chrome session. They are intentionally outside Git. Browser control was detached
when restoring the temporary mobile viewport; reattach through fresh inventory
if an override still needs clearing. No further live state was changed.

```sh
git fetch origin
git status --short --branch
git rev-parse origin/codex/waha-operations-20261202
python scripts/check_telnyx_offline.py --python .venv/bin/python --output work/reproduction -- tests/test_waha_operational_intelligence.py tests/test_waha_console.py tests/test_console_runtime.py tests/test_waha_supervised.py
```

Use the actual installed Python path if different. Record the executed result
and current remote SHA before writing. Read the approved spec, ADR 0024 and
`docs/operations/livia-console.md`; reuse the real console for operations. Do not
restore/modify live DB files directly, renew authorization implicitly or interpret
offline tests as evidence that the independently witnessed authority is complete.

## Continuidade na segunda execução de 02/12

O checkout anterior foi retomado limpo em `f9b4622ba8252f011cd5cafc20cb3547e86c2897`,
igual a origin. A correção de `ws` 8.23.1 já estava commitada/publicada; o CI
`46952941060` estava concluído com sucesso nos dois jobs. Foram reproduzidos
27 testes focados, 15 testes Node/Worker, auditoria npm sem vulnerabilidades e
20 testes Python/workerd após esse pin. O advisory é GHSA-37g9-w4hg-h9qr
(CVE-2026-140009, esgotamento de memória por respostas Pong automáticas).

A posse anterior estava relinquished; autorização desta missão e lease de
escrita com lock do SO foram obtidas. Auditorias independentes foram somente
leitura; implementações paralelas tiveram arquivos exclusivos coordenados.
Nenhum histórico publicado foi reescrito e nenhum merge foi autorizado.

Colima e console estavam parados; containers anteriores preservados. Colima foi
recuperado, o mesmo perfil comercial reconectou sem QR e a identidade esperada
foi validada. Backend retomou pausado. Contadores observados antes do deploy:
9 chamadas reservadas, 175.639 tokens, 508.219 microusd reservados, 7 intentos;
3 entregas e 3 tentativas de submissão, uma pausa individual, nenhum handoff
ativo. Knowledge e personalidade ativos v4; 22 fatos originais +18 aprovados.
A janela anterior expirou sem renovação implícita.

Implementado nesta continuidade:

- Wording proposto pelo modelo para célula simples de preço, aceito só por
  gramática restrita com igualdade de serviço/comprimento/centavos. Fonte,
  condições complexas e fallback literal continuam protegidos; sem nova ação.
- Cancelamento de resposta comum ainda não submetida quando chega nova entrada
  elegível, preservando mensagens, tentativas e uso. Sem recall de marcador,
  unknown ou confirmação de handoff. Respostas com efeitos de intake conservam
  entrega ordenada; compensar perguntas/recuperação não enviadas exige outra
  fatia transacional. Isso evita handoff por perguntas que nunca foram enviadas.
- Trace distingue candidatos e fatos renderizados, inclusive políticas
  obrigatórias; referências são finalizadas, não raw reasoning/proposal.
- Diagnóstico distingue backend acessível, ingress pronto e egress autorizado;
  falha de leitura não mostra zero fictício. Detalhes incluem modelo, tokens,
  tentativas, motivo/status e custo não reconciliado quando indisponível.
- Política local persistente preparada sem ativação: tetos absolutos de uso,
  nenhum reset, CAS/conta/aceite explícitos, boot pausado e emergência revogando.
  Grants de transporte continuam com120s. Caps máximos locais:200 chamadas,
  5milhões tokens, US$20 de reserva e200 intentos. Sugestão de UI:100 chamadas,
  1milhão tokens, US$5 de reserva e100 intentos, incluindo todo uso anterior.
- Launcher reproduzível com target macOS13. O binário anterior exigia macOS28
  neste Mac27 e falhou com -10825; compilação corrigida abriu normalmente.
  Preservado o entrypoint do virtualenv; abrir também recupera VM se o painel
  sobreviveu a uma parada do Colima. Nenhuma abertura autoriza egress.

O proprietário informou que não existe custodiante independente e que por
agora não precisa. Essa dependência foi dispensada nesta etapa; não foi
substituída por prova fictícia. AUD-01/AR-02 permanecem abertos e a nova política
local exige aceite específico do risco de restore conjunto. O inventário local
é limitado; não foi promovido o protocolo B3 de snapshots para operação ilimitada.

A revisão privada do Tally comparou export preservado, imports e versões1/3/4:
31 campos, uma submissão de02/12, 21 propostas, personalidade idêntica e22 fatos
originais preservados. Alertas heurísticos não são contradições demonstradas.
Não houve acesso novo às submissões online nesta execução: integração não
exposta no catálogo e navegador deslogado. Não inferir ausência de respostas
posteriores. Nenhuma nova informação comercial foi publicada; relatório e
roteiro WhatsApp ficam nos outputs privados, fora do Git.

Checkpoint em preparação: suíte completa, revisão final, deploy pausado, commit,
push e CI da SHA final ainda devem ser confirmados antes da entrega.

Durante a continuidade, o estado vivo avançou por ações no painel para uma nova
janela já registrada até17:58:15 BRT:12 chamadas e10 intentos. Não atribuir essa
autorização ao agente nem à nova política persistente. Antes do upgrade, a mesma
janela foi pausada, o consumo pendente drenado e os bancos/journal/ledger foram
copiados privadamente. Backend e painel foram atualizados;12 chamadas,
237.819 tokens,686.710 microusd,10 intentos e o prazo foram conferidos intactos.
A sessão continuou WORKING sem QR. Foi retomada somente a autorização vigente
que estava ativa, sem chamar a rota de nova janela ou criar política persistente.

A interface atual foi observada autenticada e ativa, incluindo limites/saldos e
opção persistente preparada. Tela móvel390x844: largura do documento390px, sem
overflow horizontal; override removido após inspeção. O aplicativo recompilado
abriu o painel atualizado com sucesso. Foi solicitado ao proprietário um teste
real de progressiva para cabelo longo após este deploy; até confirmação, a nova
realização factual é evidência automatizada, não prova de entrega ou qualidade
comercial ao vivo.

### Validação local final da continuidade

- Suíte completa offline:2.573 testes passaram, sem falhas/skips,272,95s.
  A primeira execução completa encontrou dois exemplos concretos indevidos no
  prompt genérico e uma fixture de replay que alterava timestamp. Exemplos
  removidos; replay usa a proveniência original. Não afrouxar a rejeição real de
  identidades conflitantes.144 regressões focadas passaram antes da repetição.
-20 testes Python/workerd e15 testes Node/Worker passaram novamente.
- Ruff check/format(437 arquivos),compileall,pip check,JS syntax,diff check verdes.
- pip-audit sem vulnerabilidades conhecidas; npm audit zero vulnerabilidades.
- Gitleaks no snapshot público:exatamente os três achados históricos, hashes
  iguais aos esperados pelo checker; nenhum achado novo aceito/ignorado.
- Revisões independentes corrigiram trace agentic/legacy,policy obrigatória,
  falso bloqueio de prazo na policy persistente e risco de gastar orçamento de
  intake em perguntas canceladas. Nenhum outro P1/P2 confirmado nas cercas revistas.

A publicação deste checkpoint ainda requer push normal e conferência do CI da
SHA remota. A autorização persistente segue ausente no ambiente real. Não
confundir opção implementada/testada com autorização,envio ou entrega ao vivo.

### Publicação e prova real após upgrade

Commit de implementação publicado e SHA remota conferida:
`042b5f456071d2500f493915e2708f6534bca4e6`.
PR17 atualizado e mantido em rascunho. Main e baseline Telnyx não foram alteradas.
CI desse checkpoint: run46959491045; fixtures Cloudflare já concluídas com
sucesso, job offline ainda executando no momento deste registro. Consultar CI
da SHA final após o push documental; resultado final fica também no relatório
privado de validação. Não transformar esse estado intermediário em CI aprovado.

O proprietário executou dois turnos reais após o upgrade e confirmou ambos os
recebimentos nesta conversa. A pergunta geral de progressiva produziu a tabela
aprovada e uma pergunta de comprimento: uma tentativa, delivered, sem conflito,
5.094ms. Na mesma conversa, informou cabelo longo. O modelo propôs e o parser
aceitou: “Para cabelo longo, o valor de Escova progressiva é R$ 250,00”.
Backend: uma tentativa, delivered, sem conflito, 5.768ms, gpt-6.1-sol, Knowledge e
personalidade v4, somente a célula aprovada de longo no trace. Isso comprova
continuidade e realização linguística restrita nesses turnos, não toda a bateria
comercial. Nenhum envio de teste foi originado pelo agente para clientes.

Após os dois testes: 14 chamadas reservadas, 279.789 tokens, 806.996 microusd,
12 intentos, nenhum unresolved, autorização temporária ainda ativa até17:58:15
BRT. A política persistente local continua ausente e depende de aprovação
específica dos tetos e do risco residual; não presumir aceite pela dispensa de
custodiante independente. Proposta revisável:100 chamadas,1 milhão de tokens,
US$5 de reserva e100 intentos totais, incluindo o consumo anterior.

Próxima ação: conferir o CI da SHA final publicada, consultar o status real e,
com aprovação específica da política, registrar os tetos via console autenticado
(que deixa pausado) e retomar em ação separada. Não chamar a rota de nova janela
para simular persistência. Próximos testes reais seguem roteiro privado de
objeções,agendamento,fragmentos,intervenção e falhas controladas. Não publicar
fatos novos ou inferir serviços técnicos sem a aprovação pertinente.

## Personalidade consultiva — publicação posterior de 02/12

Novo pedido explícito do proprietário, após roleplay: voz acolhedora e próxima;
preço em frase, sem dois-pontos, sem despejar tabelas de tamanhos, conduzindo a
conversa. O roleplay autoriza estilo, não seus preços ou recomendações técnicas.

Baseline desta alteração: `2efb4f819fcbb7c39575131fc0086a18f6f214a3`, conferida
igual a origin, limpa, com CI run46960682606 aprovado. A política persistente
havia sido autorizada explicitamente depois do checkpoint anterior e permanece
ativa com tetos totais100 chamadas/1M tokens/US$5 de reserva/100 intentos. Não
interpretar os registros históricos acima como o status atual do runtime.

Implementado `Personality.price_style` versionado, editável no console existente:
`catalog` mantém snapshots antigos legíveis; `conversational` conduz qualificação
antes de cotar variantes não determinadas e impede retorno ao formato de catálogo.
Modelo propõe o wording. Fallback de preço simples é uma frase fiel; valores,
unidades e condições permanecem aprovados. Seleção de variante só reconhece
cláusulas aprovadas exatas; tabelas condicionais complexas não viram intervalo
ou mínimo inferido. Handoff e orçamento de perguntas de intake permanecem cercados.
Trace conserva a fonte aprovada mesmo quando a superfície é uma frase natural.

Validação local:233 testes focados passaram; full suite2593 passou em287,02s.
A checagem final48 passou, incluindo nova regressão de trace legacy e preço
conversado. Foi corrigida uma fixture antiga de replay que reconstruía timestamp
em vez de usar a proveniência original; rejeição real de conflito foi preservada.
Ruff/format/compileall/pip check/JS syntax/diff check passaram. O CI remoto da
SHA desta alteração deve ser consultado após o push; não inferir seu resultado.

Backend e console atualizados com pausa controlada e registros privados copiados,
sem parar o WAHA ou apagar sessão. A versão editorial v5 foi salva/publicada pelo
console autenticado com CAS e aprovação do pedido atual; nenhum approve_id de
fato foi enviado. Os40 fatos e o catálogo de serviços foram comparados iguais
antes/depois. A autorização persistente e seus tetos foram comparados iguais.
Retomada apenas a mesma política existente. Uso preservado:14 chamadas,
279.789 tokens reservados,806.996 microusd,12 intentos; nenhuma inferência ou
mensagem real de teste foi criada pelo agente para esta alteração de personalidade.
A próxima conversa usa v5; não atribuir a ela entregas registradas na v4.

O risco residual AUD-01/AR-02 continua aceito e aberto. Não houve nova janela,
reset de uso, autorização financeira ampliada, fatos técnicos aprovados, mudança
de conta, exposição de credenciais, envio avulso ou merge em main.

## Correção de loop e resposta integral pelo LLM — 02/12

Baseline de código `1aba75f24ddc0e5f99444a5586a1c3efd5ee7965`, igual a origin,
branch exclusiva `codex/waha-operations-20261202`. Alterações editoriais posteriores
haviam publicado v6 (voz pessoal) e v9 (redação equivalente dos18 serviços em
primeira pessoa, com disponibilidade preservada), sem mudança no código.

O proprietário reportou loop e autorizou explicitamente respostas livres pelo
LLM, aceitando erros e alucinação. O sintoma foi observado e reproduzido com
dados sintéticos: referência a tabela de preços em uma resposta service_information
era substituída por esclarecimento fixo, inclusive após a cliente pedir explicação.
O finalizador não usava reply_text. A troca de personalidade/frases no cadastro
não corrigia essa causa. O repro anterior falhou; no novo modo conserva exatamente
o texto proposto pelo modelo. Não afirmar que foi capturado o rascunho bruto do
modelo nos turnos reais: o trace antigo registrava só a resposta final.

Implementado `response_mode=llm`, versionado e selecionável no editor existente.
O texto completo do modelo é enviado, sem montagem por partes, parser de preço,
validação factual literal ou perguntas automáticas. Prompts específicos não
contêm as regras contraditórias de descartar reply_text. Intake passa a ser
conversa livre: seus registros antigos ficam preservados, sem novos contadores
ou terminal automático. Modelo não concede ações. Identidade honesta em pergunta
direta, pedido explícito de humano, riscos, opt-out, intervenção, isolamento,
quotas, pausa e tentativa única continuam protegidos. Traces do novo modo
marcam texto como não verificado e não atribuem a ele fatos finalizados.

Validado repro,14 cenários novos,109 testes focados na primeira seleção e98 na
seleção final pelo runner com bloqueio de rede. Ruff/format/compileall/pip check,
JS syntax e diff check passaram. A invocação direta inicial da suite foi incorreta:
2603 passaram,3 falharam por importação de subprocesso e22 fixtures exigiram o
runner oficial. Os25 casos afetados passaram dentro da seleção98 com o runner
correto; nenhuma dessas falhas exigiu mudar código. A execução completa pelo
runner correto e o CI da SHA final devem ser conferidos após este checkpoint.
Não apresentar a invocação inicial como full suite verde.

Backend e console atualizados com pausa e cópias privadas; WAHA preservado e
identidade revalidada. Publicada v10 às18:30:51 BRT, response_mode=llm, exemplos
fixos removidos da personalidade. Os40 fatos, catálogo, política e tetos foram
comparados iguais. Retomada somente a política persistente já autorizada.
Uso no momento da publicação:26 chamadas,580750 tokens reservados,1651562
microusd,24 intentos. Sem unresolved e sem erros. Nenhum teste pago ou envio
avulso foi criado pelo agente. Ainda não há confirmação de conversa real na v10.

Próximos comandos: consultar CI pelo SHA de origin e resultado do runner completo;
verificar o modo publicado e estado ativo no console. Não republicar para testar,
não renovar autorização nem apagar/reprocessar turnos anteriores. O relatório
privado de validação registra os resultados finais sem gerar loop de commits.
PR17 permanece draft, sem merge. AUD-01/AR-02 continuam abertos sob o aceite já
registrado; liberdade de resposta não é alteração de escopo operacional.

## Continuidade para o Acer — handoff posterior

O CI46975422495 de7bb2644 concluiu com sucesso nos dois jobs; a execução completa
correta local passou2608 testes em283,78s. Posteriormente foi publicada v11 só no
banco privado, com tom mais receptivo, mantendo resposta integral pelo LLM,
40 fatos e política anterior. O proprietário aprovou essa versão e pediu24/7.

O destino escolhido é Acer Windows10, preservando Windows, com teto autorizado
de R$50/mês para IA, sem hospedagem paga. A preparação entregue retornou
`windows_wsl / restart_required`; não há prova de base Docker concluída, migração,
orçamento mensal implementado ou disponibilidade24/7. A checagem deste handoff
encontrou Colima parado e portas3000/8001/8765 indisponíveis no Mac. Não herdar
a frase histórica “ativo” como estado atual.

Retomar em `docs/handoffs/ACER-WINDOWS10-CONTINUE.md`, que reúne escopo,
autorizações, estado comprovado, fontes do pacote e próximos passos. Os dados
privados preservados precisam ser conferidos, não recriados a partir da baseline.
