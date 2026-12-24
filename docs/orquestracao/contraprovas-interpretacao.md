# Contraprovas de interpretação e cotação da Lívia

[Análise e proposta](interpretacao.md) · [Estado](estado.md) · [Próximos passos](proximos-passos.md)

**Investigação independente do orquestrador · 23/12/2026 · [6399d51](https://github.com/zazacknazzo/rj-studio-ai/blob/6399d51c90f601f1c65221023226b69de8c953ea/docs/handoffs/TICKET-49.md).** Todos os exemplos são fictícios. Testes locais isolados, sem inferência paga, WhatsApp, PostgreSQL ou banco do salão. Usar como casos de regressão. Estas mensagens ficam fora da amostra inédita usada para avaliar o modelo.

## 1. Uma mesma intenção escrita de formas diferentes

**13 de 20 cenários coincidiram com o esperado.** Cinco mantiveram ou criaram retorno indevido (R04, R06, R07, S04 e S08). Dois perderam interesse comercial (R05 e S06). São testes dirigidos a falhas conhecidas e variações próximas, sem estimativa da frequência no salão. O resultado mede regras atuais. Ainda falta medir uma versão que interprete a mensagem com o Luna.

Cada célula de resultado indica **serviços com oportunidade ativa / serviços com retorno aberto**. ∅ indica conjunto vazio. A seta separa mensagens recebidas em momentos diferentes. O critério adotado para R05 distingue interesse comercial de autorização para contato. Nenhuma tarefa de retorno representa envio automático.

| Caso | Entradas | Esperado | Obtido | Avaliação |
| --- | --- | --- | --- | --- |
| R01 | “Quero luzes. Me chama amanhã.” | Luzes / Luzes | Luzes / Luzes | OK |
| R02 | “Quero luzes. Me chama amanhã.” → “Obrigada!” | Luzes / Luzes | Luzes / Luzes | OK |
| R03 | “Quero luzes. Me chama amanhã.” → “Não precisa me chamar.” | Luzes / ∅ | Luzes / ∅ | OK |
| R04 | “Quero luzes. Me chama amanhã.” → “Me chama não, eu chamo vocês.” | Luzes / ∅ | Luzes / Luzes | Divergiu |
| R05 | “Quero luzes, mas não me chama, eu aviso.” | Luzes / ∅ | ∅ / ∅ | Divergiu |
| R06 | “Quero luzes, mas me chama não, eu aviso.” | Luzes / ∅ | Luzes / Luzes | Divergiu |
| R07 | “Quero luzes. Me chama amanhã.” → “Deixa que eu chamo vocês, não precisa entrar em contato.” | Luzes / ∅ | Luzes / Luzes | Divergiu |
| R08 | “Quero luzes. Não preciso de retorno.” | Luzes / ∅ | Luzes / ∅ | OK |
| R09 | “Quero corte. Se eu decidir, eu chamo vocês.” | Corte / ∅ | Corte / ∅ | OK |
| R10 | “Quero corte. Me avisa amanhã, por favor.” | Corte / Corte | Corte / Corte | OK |
| S01 | “Quero luzes, escova não. Me chama amanhã.” | Luzes / Luzes | Luzes / Luzes | OK |
| S02 | “Corte não, quero só escova.” | Escova / ∅ | Escova / ∅ | OK |
| S03 | “Quero corte e escova. Me chama amanhã.” → “Não quero mais a escova.” | Corte / Corte | Corte / Corte | OK |
| S04 | “Quero corte e escova. Me chama amanhã.” → “Não quero mais a escova. Quanto tá o corte?” | Corte / Corte | Corte + Escova / Corte + Escova | Divergiu |
| S05 | “Quero corte e escova. Me chama amanhã.” → “Não quero mais a escova.” → “Quanto tá o corte?” | Corte / Corte | Corte / Corte | OK |
| S06 | “Quero escova. Me chama amanhã.” → “Desisti da escova, quero só o corte.” | Corte / ∅ | ∅ / ∅ | Divergiu |
| S07 | “Quero escova. Me chama amanhã.” → “Desisti da escova.” → “Quero só o corte.” | Corte / ∅ | Corte / ∅ | OK |
| S08 | “Quero escova. Me chama amanhã.” → “Não quero mais escova, agora quero corte.” | Corte / ∅ | Corte + Escova / Escova | Divergiu |
| S09 | “Quero corte sem escova. Quanto custa?” | Corte / ∅ | Corte / ∅ | OK |
| S10 | “Quero luzes e corte, talvez escova.” | Corte + Luzes / ∅ | Corte + Luzes / ∅ | OK |

### Como repetir no ambiente de integração

1. Criar uma ficha fictícia verificada, sem registro anterior, por cenário. Ofertar Corte a R$ 90, Escova a R$ 65 e Luzes a R$ 320, todos fixos. Sem visita, edição de operador ou tarefa manual. Começar em 23/12/2026 às 12h de São Paulo ou congelar o relógio de teste em data equivalente. Separar mensagens por um minuto.
2. A contraprova chamou [crm_leads.observe](https://github.com/zazacknazzo/rj-studio-ai/blob/6399d51c90f601f1c65221023226b69de8c953ea/src/rj_studio_ai/livia_pg/crm_leads.py#L221-L337), montou as fichas com `crm_leads.public` e chamou [tasks._sync](https://github.com/zazacknazzo/rj-studio-ai/blob/6399d51c90f601f1c65221023226b69de8c953ea/src/rj_studio_ai/livia_pg/tasks.py#L230-L308) após **cada** mensagem, com histórico cumulativo da cliente. Usou SQLite em memória com conversão de JSON e remoção do cast `::jsonb`, sem substituir o reconhecimento de intenção. Comparou os serviços ativos e as tarefas abertas de tipo `return` após o último turno. Nenhuma resposta do modelo foi injetada nesta seção.
3. No reteste usar PostgreSQL descartável e a entrada autenticada simulada. Conferir antes e depois de agrupar mensagens, ao repetir evento, reiniciar e assumir pelo celular. Verificar também o vencimento. Em R04 o retorno mudou de amanhã para hoje. Em S04 e S05 a mesma pergunta não deve mudar o resultado da desistência. Em S06 e S07 a autorização de retorno da escova não migra para o corte.

## 2. Testes de linguagem fora da fila

| Alvo e entrada | O que a função fez | O que deve ser demonstrado |
| --- | --- | --- |
| [Dia da visita](https://github.com/zazacknazzo/rj-studio-ai/blob/6399d51c90f601f1c65221023226b69de8c953ea/src/rj_studio_ai/livia_pg/agenda_chat.py#L106-L128) em 23/12. “Tem corte amanhã depois de 15h?” e “Tem corte amanhã depois das 15h?” | A primeira expressão resultou em 25/12 e a segunda em 24/12. A presença de “depois de” em qualquer parte alterou o dia. Com oferta simulada e grade de 15 minutos, as primeiras opções foram às 15h15 em dias distintos. | Ambas apontam para 24/12, estritamente após as 15h. “Depois de amanhã às 15h” continua em 25/12. Testar também “a partir das 15h” e “tenho de sair até as 15h”. |
| [Seleção](https://github.com/zazacknazzo/rj-studio-ai/blob/6399d51c90f601f1c65221023226b69de8c953ea/src/rj_studio_ai/livia_pg/agenda_chat.py#L464-L555) após oferta fictícia de 14h e 15h | “Prefiro às 14h” e “Pode reservar às 14h” alcançaram o mesmo aceite interceptado antes de gravar. “Pode reservar às 14h se for até R$ 90” exigiu esclarecimento. | Levar em conta a pergunta efetivamente entregue. Perguntar a preferência não equivale a perguntar se deve reservar. Uma condição precisa ser resolvida. Este teste não demonstra gravação indevida. |
| [Identidade](https://github.com/zazacknazzo/rj-studio-ai/blob/6399d51c90f601f1c65221023226b69de8c953ea/src/rj_studio_ai/livia_pg/agenda_chat.py#L419-L461) | “Sou Nail Designer” resultou no nome “Nail Designer”. “Sou Ana Lima” foi reconhecido e “sou ana lima” não gerou nome no caminho normal. | Distinguir profissão de apresentação. Proposta de nome não prova titularidade. |
| [Contexto](https://github.com/zazacknazzo/rj-studio-ai/blob/6399d51c90f601f1c65221023226b69de8c953ea/src/rj_studio_ai/livia_pg/memory_extract.py#L15-L22) | “Queria luzes discretas pra disfarçar os brancos” e “Queria luzes pra minha filha” ativaram o mesmo sinal de terceiro. Em [enrich](https://github.com/zazacknazzo/rj-studio-ai/blob/6399d51c90f601f1c65221023226b69de8c953ea/src/rj_studio_ai/livia_pg/memory.py#L739-L743), esse sinal esvazia o histórico. | Separar finalidade de beneficiário. Preservar a proteção para terceiros e para um telefone compartilhado. |
| [Busca de episódios](https://github.com/zazacknazzo/rj-studio-ai/blob/6399d51c90f601f1c65221023226b69de8c953ea/src/rj_studio_ai/livia_pg/memory.py#L695-L717) após “Lembra do esmalte que eu usei?” e “Goiaba” | “Queria algo mais claro” recuperou a pergunta anterior. “Queria algo mais clarinho” retornou vazio. “Queria algo parecido, só que mais clarinho” voltou a recuperar. | A referência ao último esmalte deve continuar elegível, sem usar a fala da IA como prova de cor, venda ou estoque. A função decide se busca, não mede a qualidade da resposta. |
| [Técnica e preferência](https://github.com/zazacknazzo/rj-studio-ai/blob/6399d51c90f601f1c65221023226b69de8c953ea/src/rj_studio_ai/livia_pg/memory_extract.py#L95-L157) | Com opções Fita e Queratina, “Uso fita, aliás, troquei por queratina” propôs Fita. “Uso fita, mas agora uso queratina” propôs Queratina. “Prefiro de manhã” e “Não gosto mais de manhã” produziram “de manhã” e “manhã”, divergentes na [comparação da retirada](https://github.com/zazacknazzo/rj-studio-ai/blob/6399d51c90f601f1c65221023226b69de8c953ea/src/rj_studio_ai/livia_pg/memory.py#L460-L475). | Manter a técnica atual e revogar pelo valor normalizado. Uma exceção temporária não altera a preferência geral. São candidatos extraídos, sem teste de gravação completa. |

## 3. Valor informado, valor aprovado e valor registrado

Catálogo fictício com Corte (`cut`) por 9.000 centavos. Entrada “Quanto fica o corte?”. Usamos [run_turn](https://github.com/zazacknazzo/rj-studio-ai/blob/6399d51c90f601f1c65221023226b69de8c953ea/src/rj_studio_ai/livia_pg/luna.py#L787-L884) com autor e auditor programados para isolar o comportamento do software. Os testes abaixo não medem propensão do modelo a errar.

### Conferência do valor

Com `intake=true`, o autor programado declarou `valores=total`, sem pedido de agendamento. Ao receber correção, repetiu a resposta. O auditor programado aprovou sempre, deliberadamente falhando nos casos incorretos.

| Texto | Cálculo declarado | Parecer programado | Resultado do núcleo |
| --- | --- | --- | --- |
| “O corte custa R$ 90.” | Um corte | Aprovou com serviço e prova | Aprovado com total de 9.000 centavos |
| “O corte custa R$ 99.” | Um corte | Aprovou por engano | Retido após nova tentativa |
| “O corte custa R$ 99.” | Lista vazia | Aprovou por engano citando o serviço | Aprovado sem prova de cálculo |
| “O corte custa R$ 99.” | Lista vazia | Aprovou com alegações vazias | Aprovado sem prova de cálculo |

[price_proof](https://github.com/zazacknazzo/rj-studio-ai/blob/6399d51c90f601f1c65221023226b69de8c953ea/src/rj_studio_ai/livia_pg/quote_proof.py#L105-L118) retorna sem prova e sem erro quando faltam grupos. Exigir cobertura de cada preço atribuído ao salão, incluindo a modalidade e os qualificadores. Um orçamento da cliente, um preço histórico ou o valor de outra empresa têm origens distintas. Testar “só tenho R$ 90”, “o concorrente cobra R$ 90”, “a partir de”, preços escritos por extenso e duas variantes com mesmo valor. Nenhum envio real ocorreu.

### Passagem até o CRM

Mesma pergunta e resposta correta de R$ 90, com ficha e interesse já criados. O teste forneceu ao [registro da mesa](https://github.com/zazacknazzo/rj-studio-ai/blob/6399d51c90f601f1c65221023226b69de8c953ea/src/rj_studio_ai/livia_pg/desk.py#L144-L155) e ao [consumidor de aceite](https://github.com/zazacknazzo/rj-studio-ai/blob/6399d51c90f601f1c65221023226b69de8c953ea/src/rj_studio_ai/livia_pg/crm_leads.py#L389-L435) os objetos do turno validado. Usou tabelas mínimas em memória, vínculo único e aceite de transporte simulado. A linha completa serve de comparação com a [captura privada](https://github.com/zazacknazzo/rj-studio-ai/blob/6399d51c90f601f1c65221023226b69de8c953ea/src/rj_studio_ai/livia_pg/turn.py#L318-L321). Não é proposta de armazenar o diagnóstico completo no canal.

| Caminho | Evidência guardada | Estado do transporte | Resultado na ficha |
| --- | --- | --- | --- |
| Agenda externa com `intake=true` | Mesa do canal | Aceito | Interesse, sem centavos |
| Agenda externa com `intake=true` | Linha completa | Aceito | Interesse, sem centavos |
| Agenda interna com prova `price` | Mesa do canal | Aceito | Cotado, 9.000 centavos |
| Agenda interna com prova `price` | Linha completa | Aceito | Cotado, 9.000 centavos |
| Agenda interna com prova `conversation` e preço auditado por serviço | Mesa do canal | Aceito | Interesse, sem centavos |
| Mesmo caso `conversation` | Linha completa | Aceito | Cotado, 9.000 centavos |
| Agenda interna com prova `price` | Mesa do canal | Pendente | Interesse, sem centavos |

**Conclusão para a integração.** Há duas lacunas. A agenda externa usa `price_proof`, mas o consumidor procura `agenda_proof`. A cotação espontânea interna também exige campos que a mesa descarta. Preservar uma prova mínima comum e consumi-la uma única vez após o evento certo. Não confundir aceite do provedor com entrega ou leitura. Repetir com a versão de catálogo trocada, uma mensagem de cliente intercalada, edição pela recepção e uma entrega incerta.

## 4. Regressão existente

Em cópia de `git archive` da revisão examinada, 189 testes passaram e 15 foram ignorados por dependerem de PostgreSQL descartável, MiniLM local ou Worker de teste. A seleção usou os arquivos de teste de Luna C, ensaio 49, fluência da agenda, extração e diálogo de memória, prova de preço, integração 49, provas do Luna, atualização 49, recepção e medição. É uma bateria pré-existente separada das contraprovas. O próximo reteste integrado deve rodar no ambiente próprio do executor com saída capturada.
