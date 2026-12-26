# Jornada em f0b1575 · reprovada

Retenção sem efeito nos dois modos. Na própria o auditor impediu corretamente a autorização condicional, mas o servidor impediu também a resposta. Na externa houve veto e a continuação voltou a perguntar a composição já conhecida. ∅ identifica o silêncio.

## Própria

| Caso | Cliente fictícia | Entrega | Fontes da leitura | Itens nos eventos | Cálculo em centavos | Agenda | Voto inicial / final | Estado | Visitas | Pedidos | Chamadas | ms | µR$ |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| central.1 | Oiê, quanto sai se eu fizer pé e mão juntos aí? | Oiê! Pé e mão juntos ficam R$ 90, com esmaltação comum nos dois. Quer ver um horário? | customer | unha-p/unha-m | 9000 | conversation  | sim / · | approved,accepted | 0 | 0 | 2 | 5313 | 11772 |
| central.2 | Consegue encaixar pra sábado dia 26? | Consigo sim! No sábado, dia 26, tenho estas opções: pé às 8h e mão às 8h45, terminando às 9h15; pé às 8h15 e mão às 9h, terminando às 9h30; ou pé às 8h30 e mão às 9h15, terminando às 9h45. Qual fica melhor? | h0, customer | · | · | options 2026-12-26 | sim / sim | approved,accepted | 0 | 0 | 4 | 10379 | 21612 |
| central.3 | Isso, os dois pra mim. Mas de manhã não, só depois do almoço. | Perfeito, os dois pra você depois do almoço. Tenho pé às 12h e mão às 12h45, terminando às 13h15; pé às 12h15 e mão às 13h, terminando às 13h30; ou pé às 12h30 e mão às 13h15, terminando às 13h45. Qual horário você prefere? Pra reservar, preciso também do seu nome completo. | customer, h0, h2, h3 | unha-p/unha-m | · | options 2026-12-26 | sim / sim | approved,accepted | 0 | 0 | 4 | 12300 | 25920 |
| central.4 | do meio da tarde, umas 15h tem? queria sair até 16h30 | Tem sim! Pé às 15h e mão às 15h45, terminando às 16h15, então você sai antes das 16h30. Pra reservar, me passa seu nome completo? | h2, h4, h5, customer | · | · | options 2026-12-26 | sim / sim | approved,accepted | 0 | 0 | 4 | 10775 | 24108 |
| central.5 | Fico com as 15 se for um logo depois do outro. É isso mesmo? | ∅ | h7, customer | unha-p/unha-m | · | conversation 2026-12-26 | veto / · | review,sem entrega | 0 | 0 | 2 | 10915 | 18276 |

## Externa

| Caso | Cliente fictícia | Entrega | Fontes da leitura | Itens nos eventos | Cálculo em centavos | Agenda | Voto inicial / final | Estado | Visitas | Pedidos | Chamadas | ms | µR$ |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| central.1 | Oiê, quanto sai se eu fizer pé e mão juntos aí? | Oiê! Pé e mão juntos ficam R$ 90, com esmaltação comum nos dois. | customer | unha-p/unha-m | 9000 | conversation  | sim / · | approved,accepted | 0 | 0 | 2 | 4831 | 10476 |
| central.2 | Consegue encaixar pra sábado dia 26? | ∅ | h0, h1, customer | unha-m/unha-p | · | conversation  | veto / veto | review,sem entrega | 0 | 0 | 4 | 12851 | 21960 |
