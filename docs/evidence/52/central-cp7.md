# Jornada central em b60d10a · aprovação parcial

Capturas fictícias com os dois Lunas reais. ∅ marca retenção. A agenda própria registrou a combinação em uma visita com dois itens somente depois da autorização atual. No modo externo o voto confundiu as capacidades da assistente e da equipe. O reparo aprovado omitiu a prova do pedido e nenhuma solicitação foi gravada. As durações estão em milissegundos e os custos em microreais.

## Própria

| Caso | Cliente fictícia | Entrega | Fontes da leitura | Itens nos eventos | Cálculo em centavos | Agenda | Voto inicial / final | Estado | Visitas | Pedidos | Chamadas | ms | µR$ |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| central.1 | Oiê, quanto sai se eu fizer pé e mão juntos aí? | Oiê! Pé e mão juntos ficam R$ 90. A manicure inclui esmaltação comum das mãos, e a pedicure dos pés. | customer | unha-p/unha-m | 9000 | conversation  | sim / · | approved,accepted | 0 | 0 | 2 | 5940 | 11724 |
| central.2 | Consegue encaixar pra sábado dia 26? | Consigo sim! No sábado, dia 26, tenho essas opções pra pé e mão: 8h, terminando às 9h15; 8h15, terminando às 9h30; ou 8h30, terminando às 9h45. Qual fica melhor pra você? | h0, customer | unha-m/unha-p | · | options 2026-12-26 | sim / sim | approved,accepted | 0 | 0 | 4 | 12329 | 22620 |
| central.3 | Isso, os dois pra mim. Mas de manhã não, só depois do almoço. | Perfeito, os dois pra você depois do almoço. No sábado, dia 26, tenho estas opções: manicure às 12h e pedicure às 12h30, terminando às 13h15; manicure às 12h15 e pedicure às 12h45, terminando às 13h30; ou manicure às 12h30 e pedicure às 13h, terminando às 13h45. Qual horário você prefere? | customer, h1, h2 | unha-m/unha-p | · | options 2026-12-26 | sim / sim | approved,accepted | 0 | 0 | 4 | 10388 | 26124 |
| central.4 | do meio da tarde, umas 15h tem? queria sair até 16h30 | Tem sim! Às 15h a manicure e às 15h30 a pedicure, terminando às 16h15. Pra reservar, me passa seu nome completo? | customer, h1, h2, h3, h4, h5 | · | · | options 2026-12-26 | sim / sim | approved,accepted | 0 | 0 | 4 | 11799 | 25128 |
| central.5 | Fico com as 15 se for um logo depois do outro. É isso mesmo? | Isso mesmo: manicure às 15h e, logo em seguida, pedicure às 15h30, terminando às 16h15. Pra deixar reservado, me passa seu nome completo? | h6, h7, customer | · | · | conversation  | sim / · | approved,accepted | 0 | 0 | 2 | 6532 | 14544 |
| central.6 | Pode reservar as 15 pros dois no meu nome, Bruna Valença. | Prontinho, Bruna! Ficou reservado pra sábado, 26/12: manicure às 15h com a Lia e pedicure às 15h30, também com a Lia. | h8, h9, customer | unha-m/unha-p | · | receipt 2026-12-26 | sim / sim | approved,accepted | 1 | 0 | 4 | 11311 | 28752 |

## Externa

| Caso | Cliente fictícia | Entrega | Fontes da leitura | Itens nos eventos | Cálculo em centavos | Agenda | Voto inicial / final | Estado | Visitas | Pedidos | Chamadas | ms | µR$ |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| central.1 | Oiê, quanto sai se eu fizer pé e mão juntos aí? | Oiê! Pé e mão juntos ficam R$ 90: R$ 50 do pé e R$ 40 da mão. A esmaltação comum já está incluída nos dois. | customer | unha-p/unha-m | 9000 | conversation  | sim / · | approved,accepted | 0 | 0 | 2 | 5926 | 10212 |
| central.2 | Consegue encaixar pra sábado dia 26? | Não consigo consultar as vagas por aqui, mas posso pedir pra equipe conferir. Você prefere algum período no sábado, dia 26? | h0, customer | unha-m/unha-p | · | conversation  | sim / · | approved,accepted | 0 | 0 | 2 | 7135 | 11892 |
| central.3 | Isso, os dois pra mim. Mas de manhã não, só depois do almoço. | ∅ | h2, h3, customer | unha-p/unha-m | · | conversation  | veto / sim | review,sem entrega | 0 | 0 | 4 | 20435 | 27252 |
