# D33 na ficha, nas oportunidades e na fila

A base foi `558bea76188b9822aa0b8cacaf4ad626f84423ee`. A revisão seguiu a
[prova de interpretação contextual](https://github.com/zazacknazzo/rj-studio-ai/blob/37365774d4ad143ba4a1b0def875e9e07ce011eb/docs/orquestracao/missao-recepcao-agenda.md#prova-de-interpretação-contextual).
As contraprovas usaram dados fictícios e PostgreSQL descartável. O caso de
reserva passa pela API, pelos dois papéis simulados no transporte HTTP e pela
saída capturada. Outras provas injetam diretamente as decisões ou exercitam
a projeção da fila. Não houve chamada paga nesta verificação.

## O que reprovou

O primeiro conjunto de sete provas teve cinco falhas. Uma segunda rodada com
duas provas adicionais encontrou mais uma. Os resultados estão descritos em
[test_luna_consumers53.py](../../../tests/test_luna_consumers53.py).

| Caminho | Antes | Depois |
| --- | --- | --- |
| Preço e ficha após reserva | Em I2, a leitura trouxe uma consulta da própria cliente sobre a pedicure já agendada. O CRM abriu outra oportunidade, depois marcada como cotada. Reproduzimos com outro catálogo e outro peso. | A resposta capturada informa R$ 45, a memória contém 109,65 g e há só uma oportunidade da pedicure, vinculada à visita. A cotação combinada de R$ 75 cria oportunidade só para a manicure. Um novo interesse expresso em outra pedicure abre uma oportunidade distinta. Uma visita ao final, sem tarefa aberta. |
| Retorno de contato | Duas falhas. Mensagens da equipe atribuídas a `Equipe` e `Você` podiam dar baixa num retorno mesmo tratando de outro assunto. | A fila preserva a origem e a data do retorno autorizado. Uma fala da equipe, isoladamente, também não cria autorização. Cumprimento ou alteração são ações explícitas na fila. |
| Recusa no canal | Um comando de descadastro numa linha impedia a criação de tarefa, mas podia deixar aberto um retorno já materializado. | A mesma verificação por linha impede criar a ficha inicial e cancela o retorno projetado. |
| Fonte de preferência | Uma referência histórica inexistente era substituída pela coincidência do valor com um trecho da pergunta atual. | Sem origem verificada, nenhuma preferência é gravada. |
| Campo ausente do contexto | Ao injetar uma proposta com o ID correto do 11º campo e um recibo pretendido, a escrita passava embora o autor só recebesse dez campos. | A escrita exige o campo visível e gravável antes de qualquer mudança comercial. A gravação e a confirmação sem essa prova são barradas. |

## Decisões e controles

- Em `crm52`, o evento `query` pode consultar um serviço já reservado sem
  reabrir a venda. O vínculo usa a titular, o remetente, o serviço ou sua
  família publicada, o estado e a data e hora futuras. Havendo duas visitas,
  inverter a ordem não altera o resultado. A busca de remarcação tem alvo
  explícito. Um novo interesse, escolha, substituição ou busca de nova vaga
  conserva seu efeito. Nenhuma comparação de palavras decide o assunto.
- Em `tasks`, o modo contextual usa o evento autorizado de retorno geral ou
  a oportunidade por serviço. A equipe pode registrar tarefas manualmente.
  Desativar a leitura da prosa da equipe implica que uma promessa feita só no
  chat precisa ser registrada pela recepção na fila. Os modos anteriores
  conservam o comportamento de compromisso humano.
- Na entrada, `crm.observe` estabelece o vínculo e suspende retornos antigos.
  Em modo contextual, a execução sai antes da extração de nome, fatos e
  intenções. `turn` e `ycloud` chamam `crm52.enrich`. A recuperação de episódios
  usa `memory.search` com `expand=False`. O caminho de sugestões simuladas já
  exclui esse modo em `assist`. O extrator anterior em `memory_extract` não
  precisou de novas regras. A proteção contra dados sensíveis continua
  incidindo nos campos e valores propostos.
- Na prova de isolamento, chamadas aos parsers anteriores fazem o teste falhar.
  Três respostas curtas, cada uma repetida com eventos de retorno e recusa,
  produziram a data aprovada e depois nenhuma tarefa de retorno. Um pedido
  textual de ligação injetado com a decisão de simples consulta não concedeu
  permissão. A memória reteve só a preferência da titular. A de terceiro, a
  recusada e a sensível ficaram fora da ficha.

Essas provas verificam os efeitos das decisões fornecidas. A identificação de
uma nova demanda pelo autor e a qualidade da conversa com os dois modelos
reais exigem avaliação separada.

## Reprodução

Na árvore de trabalho sobre a base indicada, o conjunto final abaixo passou
em 129 de 129 testes em 66,11 segundos, sem ignorados. É preciso um PostgreSQL
descartável configurado para os testes do projeto.

```bash
LIVIA_PG_TEST=1 LIVIA_PG_PORT=56653 PYTHONPATH=src:tests:checks/livia \
  .venv/bin/python -m pytest -ra --tb=short tests/test_luna_consumers53.py \
  tests/test_crm.py::test_dedup_relink_and_opt_out tests/test_luna_contact51.py \
  tests/test_luna_evidence53.py
```

Antes da última mudança do descadastro por linha, os sete casos iniciais mais
três controles passaram em 87,09 segundos. Os controles foram
`test_move_search_keeps_one_booked_opportunity_and_allows_independent_queries`
de `test_agenda_revocation53.py`, `test_field_origin_and_postcondition` de
`test_agenda_ficha53.py` e `test_mixed_subjects_and_memory_revocation` de
`test_crm52.py`. Há sobreposição entre os conjuntos.
