# Uma agenda entre a cliente e a recepção

A [prova integrada](../../../tests/test_agenda_shared53.py) percorre os endpoints da instalação de equipe e lê os efeitos no PostgreSQL descartável. Em cada percurso, a empresa e o banco identificados no primeiro início permaneceram os mesmos ao ligar a captura e ao desligá-la. Os dois papéis de Luna foram **programados** na fronteira do provedor. A busca, os cálculos, as permissões, a gravação e a fila de entrega foram executados pela aplicação. Sem WhatsApp ou inferência paga.

| Bloqueio pela recepção | Oferta entregue e aceita | Remarcação humana | Horários lidos no próximo turno |
| --- | --- | --- | --- |
| 14h a 15h | 15h a 16h15 | 16h | 16h e 16h45 |
| 14h a 14h37 | 14h37 a 15h52 | 16h18 | 16h18 e 17h03 |

A recepção bloqueou o horário sem adaptador. A consulta de pedicure e manicure gerou duas oportunidades e nenhuma visita. O aceite usou o identificador da oferta entregue, sem reenviar a composição. A ficha passou a associar os dois serviços à visita confirmada de R$ 75. A recepção remarcou essa visita. Ao perguntar como ficou, a cliente obteve a hora atual. O contexto já não oferecia o comprovante vencido. Houve dois recibos da visita, criação pela Lívia e alteração pela conta de recepção. A consulta final preservou a versão 2.

Depois da desconexão, o reinício invalidou a sessão antiga, preservou o bloqueio, a visita e a ficha e manteve os dados ocultos da profissional de outra coluna. Em cada percurso o laboratório mostrou as três respostas aceitas pela captura. Foram 12 etapas simuladas, quatro por turno com ferramenta, e zero chamadas reais. O ensaio não avalia naturalidade.

```sh
LIVIA_PG_TEST=1 LIVIA_PG_PORT=56653 .venv/bin/python -m pytest -ra tests/test_agenda_shared53.py
```

No Mac, 2/2 aprovações em 46,36 s, sem exclusões no XML do pytest. O conjunto PostgreSQL de `scripts/ci_agenda.sh` seleciona ambos os casos pelo padrão `tests/test_agenda*.py`. Na preparação da prova, uma expectativa de três etapas omitiu a conferência do plano. Uma votação programada tratou a releitura como efeito novo e a resposta ficou retida por falta de novo recibo. O ensaio final usa o fato consultado como evidência do horário atual. Essas correções foram no teste.
