# Lívia · relatório local da issue 22

## S0 · comparação no Mac

Mac arm64, macOS 27.0.1, CPython 3.14.7, Node 26.10.0. Origem
`zazacknazzo/rj-studio-ai`. Cada árvore saiu de `git archive <ref>`.
Comparação com dependências da candidata, sem usar ambientes ou bancos antigos.
Os testes de main usaram pytest 9 da candidata, fora da faixa dev antiga.
Os demais usaram o bloqueio de rede Python de scripts/check_telnyx_offline.py.
Colunas de commits exclusivos no sentido referência / candidata.

| Referência | SHA | Exclusivos | Diff para f78977f | Testes executados |
|---|---|---|---|---|
| main | af1c9eb | 0 / 251 | 586 arquivos | 29 passaram, diretório tests |
| codex/waha-operations-20261202 | 9734017 | 0 / 33 | 124 arquivos | 28 passaram, test_waha_continuity e test_waha_operational_intelligence |
| codex/ycloud-continuous-budget-20261205 | 928c051 | 0 / 20 | 97 arquivos | 87 passaram, test_ycloud_live, test_ycloud_continuous e test_ycloud_usage |
| codex/v1-final-review-20261206 | cdcfb30 | 2 / 2 | 19 arquivos | 37 passaram, 1 falhou, test_independent_review_regressions, test_ycloud_batching e test_ycloud_audio |
| codex/livia-continuity-20261209 | f78977f | 0 / 0 | nenhum | base da comparação integral |

Reproduzir com `git merge-base REF f78977f`, `git rev-list --left-right --count REF...f78977f`
e `git diff --shortstat REF f78977f`. Também são ancestrais 966d684 (WAHA aberto)
e df0b81d (YCloud live). Revisão final e continuidade compartilham 6a1ba2b.
7a17f8e e cdcfb30 só documentam áudio. c54d8bc acrescenta recuperação e testes.
A escolha preserva esse código sem importar configurações operacionais.

Não encontrei f409755 nos objetos locais nem pelo endpoint de commits do
GitHub (422). A busca por comportamento encontrou 7e9c640 (handoff durável),
2072810 (pausa por atividade humana) e 6054ecd (controle, histórico e revisão).
O console permite revisar e liberar handoff e pausar/retomar conversa. Não
encontrei baixa de pendência independente com o contrato da prévia no runtime.
Não se pode afirmar equivalência integral sem o objeto original.

## Inventário do núcleo

Verificado significa exercitado com fixtures locais. Não há prova de disponibilidade externa.

| Capacidade | Estado local e evidência | Limite |
|---|---|---|
| Pendências humanas | Parcial. conversation_handoffs, test_human_handoff, test_waha_console | Resolver mantendo a pausa é simulado em S1 |
| Personalidade e conhecimento | Verificado em test_knowledge_versions, publicação com revisão, histórico e reversão | Conteúdo e políticas ainda assumem salão |
| Memória | Verificada em test_ycloud_live e test_waha_open_inbound | Contexto por conversa, sem prova entre empresas |
| Agrupamento e fila | Verificados em test_ycloud_batching e test_independent_review_regressions | Sem teste de carga real |
| Áudio | Parcial. test_ycloud_audio, mídia sintética | Util-linux prlimit obrigatório pelo ADR 0031, indisponível no macOS nativo. Sem inferência paga |
| Canal e disponibilidade externa | Desconhecida. Testes locais de adaptadores, timeouts e executores | Nenhuma conta conectada pela prévia |
| Retomada | Parcial. test_ycloud_continuity e supervisor, pausa e restart | Sem teste físico ou de disponibilidade contínua |
| Orçamento | Verificado em test_ycloud_usage e test_ycloud_continuous | Reservas simuladas. Nenhuma fatura validada ou alteração de teto |
| Restauração | Parcial. test_offline_recovery e test_g0_staging_smoke | AUD-01 aberto |
| Deduplicação | Verificada em test_ycloud_live e test_waha_cloudflare_integration | Replay local bloqueado, sem prova contra rollback simultâneo |
| Isolamento entre empresas | Ausente nesta etapa | S3, fora da autorização |

AUD-01 continua aberto. O laboratório detecta restaurações parciais, mas
não demonstra independência administrativa das duas raízes. O teste
test_stale_restore_remains_quarantined_and_exposes_legacy_aud01_gap mostra o
limite do store legado. AR-02 tem proteção específica na composição YCloud
estrita (test_ycloud_live, permissão de uso único, bytes, dono, lease, pausa,
witness e ambiguidade). O resultado não se estende ao store genérico ou
a outros canais. Nenhuma exceção comercial histórica foi transferida.

## Correção de ordenação

Antes, três dos quatro casos novos da issue 19 falharam. A ordem local de
inserção cancelava a resposta sem submissão por uma mensagem suprimida
dez minutos mais antiga, entre fragmentos ou com horário igual ao último.
Agora o recibo da correção e os de todos os fragmentos precisam de evidência
temporal válida e a correção deve ser estritamente posterior. Mantidos o
caminho de mensagens elegíveis para geração, a transação, o lock, as revisões
e os marcadores de submissão. Cinco regressões novas incluem replay, horário
ausente, outra conversa e correção posterior. Nenhuma alteração de esquema.

## Dependências da operação original e pontos de extensão

O console atual agrupa ativação, canal, orçamento e ocorrências em Atendimento,
controle e reconciliação em Conversas reais e versões, importações e avaliações
em Inteligência. A prévia fica separada e usa apenas dados em memória.
A marca do console, livia_persona.py, salon_knowledge.py, appointment_intake.py,
as condições de grounding e as regras de comprimento/preço em
operational_intelligence.py ainda dependem do contexto original. O catálogo,
as aprovações e o vocabulário dos testes V1 não são uma base genérica pronta.

Em discussão futura, separar conteúdo e tom na configuração versionada,
sistemas externos nos adaptadores e preservar no núcleo a pausa, ordenação,
memória e deduplicação. Antes de S3 faltam escopo autenticado e verificação
do destino no ingresso e na saída, segregação de bancos, busca, credenciais,
filas, anexos, caches, auditoria e orçamento, com testes de isolamento e
restauração. Não há registro de módulos, seletor ou backend multiempresa.
