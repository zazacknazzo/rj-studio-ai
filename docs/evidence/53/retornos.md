# Retornos, pedidos externos e veto da reserva

A [prova de E e J](../../../tests/test_agenda_returns53.py) usa a aplicação de equipe, a captura de entrega e bancos PostgreSQL descartáveis. Os dois papéis de Luna são programados na fronteira do provedor. O teste confronta as respostas aceitas com os registros da ficha, da fila e da agenda. Sem inferência paga, transporte externo ou cliente real. A prova mede operações e autorizações. A interpretação das mensagens e a naturalidade da resposta permanecem fora deste ensaio.

## Falha reproduzida e correção

Em `454f888`, o laboratório guardava o pedido para a agenda externa na tabela de solicitações e na inspeção. A recepção via **zero itens na fila**, inclusive depois de corrigir serviço, data e período. A tarefa do canal operacional vinha da caixa de entrada do canal. A captura local não possuía essa origem. O teste detectou a lacuna ao passar da leitura do pedido para a leitura da fila.

A [fila](../../../src/rj_studio_ai/livia_pg/tasks.py) passou a ler as solicitações em aberto das conversas marcadas como externas no laboratório. A tarefa de conferência mostra serviço, data, período e, quando informada, a preferência de profissional. A versão acompanha a revisão do pedido. Correções preservam a atribuição da tarefa aberta. O canal operacional continua usando sua própria caixa de entrada.

**Limite da captura.** Resolver a tarefa encerra a conferência da recepção. O pedido continua visível na inspeção como solicitação registrada. A ação não dá baixa em sistema externo, não comunica a cliente e não confirma horário. O laboratório não possui a transição autenticada de encerramento da mesa do canal.

| Contraprova | Resultado observado |
| --- | --- |
| J · Iniciativa, correção e recusa | “Eu mesma volto” deixou zero retornos. Um pedido explícito para amanhã às 15h10 gerou um retorno. A correção para depois de amanhã às 17h35 deixou somente o segundo, inclusive na inspeção logo após a entrega. A ficha acompanhou a data e a preferência de hora. A recusa retirou o retorno. |
| J · Pedido externo | Pé e mão à tarde passaram a somente mão em outra data às 16h. Uma solicitação, uma tarefa atualizada com a mesma responsável, zero visitas e zero retornos. A versão antiga recebeu HTTP 409. Após conclusão da conferência, outro pedido idêntico reabriu a tarefa e a repetição do comando antigo não a fechou. |
| E e J · Veto seguido de autorização | Uma tentativa de reserva condicionada a metade do preço foi vetada. A resposta entregue esclareceu os 45 minutos da pedicure. A continuação recebeu zero comandos e zero eventos de escrita. A ficha não recebeu o nome, a agenda não recebeu visita nem recibo. Nova busca e aceite pelo valor normal produziram uma visita de duas etapas e um recibo. |
| E · Voto indevido | Apesar do voto favorável programado, o servidor encontrou uma condição de cupom explícita na operação, devolveu `not_authorized` e não gravou visita. A resposta entregue esclareceu a duração da manicure. |

A execução integra o conjunto PostgreSQL de `scripts/ci_agenda.sh`. Na árvore de integração, passaram 4/4 casos novos e 2/2 regressões da fila. Na repetição do pedido externo com a prova do laboratório anterior, passaram 2/2. Os três casos do canal foram inicialmente pulados por falta de `workerd`. Em cópia descartável de `454f888` com a alteração da fila, as dependências fixadas em `infra/waha-authority` e `LIVIA_WORKER_TEST=1`, passaram 3/3 em 27,03 s. Na mesma cópia, 4/4 casos novos passaram em 37,63 s. O Worker e o transporte eram locais.

Para repetir com as dependências privadas de teste e o Worker local preparados, ajuste a porta ao banco descartável.

```sh
LIVIA_WORKER_TEST=1 LIVIA_PG_TEST=1 LIVIA_PG_PORT=56653 .venv/bin/python -m pytest -ra \
  tests/test_agenda_returns53.py tests/test_care_tasks.py tests/test_luna_channel52.py
```
