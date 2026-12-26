# CRM, memória e contato na revisão contextual

## Reprodução em 3bb814f

Antes da alteração, uma publicação sintética tinha apenas Corte, de ID
`svc-a`. Enviamos duas consultas ao banco descartável, cada uma de uma
nova cliente. Ambas receberam uma proposta programada `query` da titular,
com o mesmo ID, trecho atual integral e aprovação do ensaio. A pergunta
sobre aparar as pontinhas não abriu interesse. A pergunta com a palavra
Corte abriu. A comparação isolou o efeito da reconciliação após o modelo.

Em outra prova de `crm_turn._resolve`, a cotação informal de dois serviços
de unhas com os dois IDs corretos terminou sem oportunidades. A versão
literal abriu as duas. Uma desistência indicada pela ordem manteve as duas
abertas. Um pedido coloquial de retorno sobre a primeira deixou ambas sem
prazo. Essas entradas foram inventadas para o laboratório.

## O que decide cada etapa

| Etapa em `contextual` | Decisão retirada do caminho | Verificação em vigor |
| --- | --- | --- |
| `crm.observe` e `crm_turn.receive` | Classificação de nome, interesses, objeções, preferências e retorno por texto antes do autor | Entrada autenticada, contato provisório, ordem, janela de controle e suspensão das tarefas de retorno já materializadas |
| `crm52.enrich` | Descartar histórico por suspeita textual de terceiro, exigir palavra de referência ou impor uma pergunta conforme a quantidade de resultados | Vínculo único, finalidade dos campos, titularidade, corte por revogação, atraso ou troca de vínculo. Para episódios, busca híbrida sem expansão de termos e visita concluída da titular. Resultados são candidatos |
| `crm52.reconcile` e `current_batch` | Reconsultar grafia do catálogo e analisar cláusulas para corrigir o sentido escolhido pelo autor | Proposta ligada ao lote, trecho da entrada atual, escopo da pessoa, aprovação independente, publicação, última versão e consumo uma vez. Um interesse aceita serviço sob avaliação e serviço com variantes ainda em aberto |
| Memória e identidade | Separar fragmentos e reconhecer profissão, preferência ou apresentação por expressão local | Nome completo declarado só rotula contato vazio. Nome divergente aciona conferência. Tipos, opções publicadas, finalidade, expiração, proteção preexistente para dados sensíveis e correções da equipe limitam gravação e leitura |
| Contato e Pendências | Procurar na fala da cliente verbo, condição, sinal de pergunta, destinatário, nome de serviço e dia de retorno | `contact` no voto, pedido da titular, dia civil válido no fuso da empresa, escopo e ausência de condição em aberto. Recusa protege antes de eventual nova autorização. A fila continua reconhecendo compromissos escritos pela equipe e respeita bloqueios |
| Cotação e agenda | Dar crédito pela mera ocorrência de importâncias ou pelo nome do serviço na conversa | Assunto da titular, cálculo em centavos, ID, versão da oportunidade e aceite do texto exato. A escrita da visita, sob a mesma trava, só avança a versão das oportunidades que ela própria alterou |
| Assistência | Expor o exemplo heurístico do painel privado como sugestão contextual | No canal isolado, fonte atual e dois papéis sob as reservas existentes. Gerar sugestão não aplica os eventos nem envia a resposta. Revogar a memória invalida o rascunho |

Os modos anteriores permanecem separados para comparação e recuo. O modo
contextual não acrescenta chamada de classificação nem permite ao autor
selecionar uma ficha. O mecanismo local de vetores continua como índice de busca.
A omissão simultânea de uma recusa pelo autor e pelo auditor permanece um risco.
A fila serve à conferência humana e não tem permissão de envio autônomo.

## Provas programadas

- [PostgreSQL e painel](../../../tests/test_crm52.py) exercitam mudança parcial,
  suspensão durante nova entrada, recusa, consentimento inválido, reentrega,
  intervenção da equipe, duas pessoas, primeira apresentação e conflito de
  identidade. O teste interrompe caso o caminho contextual invoque os
  antigos classificadores de texto do CRM. Outro controle retira o vínculo
  entre histórico e ficha quando a equipe muda a titular, mesmo que não
  houvesse memória estruturada.
- [Webhook assinado e Worker local](../../../tests/test_luna_channel52.py)
  usam transporte capturado e respostas programadas. Cada uma das cinco
  entradas do pedido externo foi reapresentada com o mesmo ID. A primeira
  cotação errada de R$ 99 foi corrigida e auditada novamente. O único
  aceite do orçamento de R$ 90 registrou R$ 40 e R$ 50 nas oportunidades
  correspondentes. As quatro primeiras entradas não geraram pedido de
  conferência. A quinta deixou um pedido com os dois serviços, dia e
  horário. Cinco saídas aceitas, doze chamadas ao dublê registradas pelo
  Worker, uma pendência e nenhuma reserva ou tarefa de retorno.
- Um veto por recusa omitida suspendeu o retorno anterior, preservando o
  identificador da tarefa. Na via de assistência a preferência chegou
  à proposta, sem alterar oportunidades, registrar visita ou enviar a
  sugestão. A exclusão da memória invalidou a sugestão.

Essas provas aferem autoridade, consistência e integração. A avaliação
conversacional exige ensaio próprio com os dois Lunas reais na revisão
congelada, além do julgamento da recepção e do proprietário.

Em cluster PostgreSQL descartável preparado com pgvector, pesos locais e
Worker de teste, usar a porta da cópia em `LIVIA_PG_PORT`.

```bash
export LIVIA_PG_TEST=1 LIVIA_WORKER_TEST=1 LIVIA_SEMANTIC_TEST=1 PYTHONPATH=src:tests
.venv/bin/python -m pytest -ra tests/test_crm52.py tests/test_luna_channel52.py \
  tests/test_luna_crm_review51.py tests/test_luna_contact51.py tests/test_memory51.py
```
