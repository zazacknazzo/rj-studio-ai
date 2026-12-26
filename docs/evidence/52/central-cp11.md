# Jornada em ea03b9e · reprovada

Na própria a soma calculada foi R$ 90. A proposta “Oii! Pé e mão juntos ficam R$ 90, com esmaltação comum nos dois.” foi aprovada pelos dois papéis. O auditor citou os dois serviços publicados na alegação de preço. O servidor não reconheceu as referências completas aos componentes como prova da cesta calculada e reteve a fala. Zero entrega e zero visita.

Na externa a conferência autorizada recebeu uma atualização. O pedido salvo passou de “depois do almoço” para “às 15h, precisa sair até 16h30” no mesmo dia e para o mesmo conjunto. Conferência independente no PostgreSQL da fila de captura constatou uma única solicitação em handoff após o ajuste, quatro entregas aceitas, oito chamadas, nenhuma visita. A assistente não consultou nem alterou a agenda oficial. Não houve contato externo. ∅ indica ausência de entrega.

## Própria

| Caso | Cliente fictícia | Entrega | Fontes da leitura | Itens nos eventos | Cálculo em centavos | Agenda | Voto inicial / final | Estado | Visitas | Pedidos | Chamadas | ms | µR$ |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| central.1 | Oiê, quanto sai se eu fizer pé e mão juntos aí? | ∅ | customer | unha-p/unha-m | 9000 | conversation  | sim / sim | review,sem entrega | 0 | 0 | 4 | 10338 | 20088 |

## Externa

| Caso | Cliente fictícia | Entrega | Fontes da leitura | Itens nos eventos | Cálculo em centavos | Agenda | Voto inicial / final | Estado | Visitas | Pedidos | Chamadas | ms | µR$ |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| central.1 | Oiê, quanto sai se eu fizer pé e mão juntos aí? | Oiê! Pé e mão juntos ficam R$ 90, com esmaltação comum nos pés e nas mãos. | customer | unha-p/unha-m | 9000 | conversation  | sim / · | approved,accepted | 0 | 0 | 2 | 6432 | 10524 |
| central.2 | Consegue encaixar pra sábado dia 26? | Posso pedir pra equipe conferir o sábado, dia 26. Você prefere de manhã ou à tarde? | customer, h1 | unha-p/unha-m | · | conversation  | sim / · | approved,accepted | 0 | 0 | 2 | 8271 | 13068 |
| central.3 | Isso, os dois pra mim. Mas de manhã não, só depois do almoço. | Tá, vou pedir pra equipe conferir pé e mão pra você no sábado, dia 26, depois do almoço. Ainda não é uma reserva confirmada; a equipe precisa verificar a disponibilidade. | h1, customer | unha-m/unha-p | · | conversation  | sim / · | approved,accepted | 0 | 1 | 2 | 7375 | 13416 |
| central.4 | Pode ajustar o pedido pra conferirem os dois pra mim às 15h? Preciso sair até 16h30. | Claro, vou ajustar o pedido pra equipe conferir pé e mão pra você no sábado, dia 26, às 15h, considerando que você precisa sair até 16h30. Ainda depende da confirmação da equipe, não é uma reserva confirmada. | h5, customer | unha-p/unha-m | · | conversation  | sim / · | approved,accepted | 0 | 1 | 2 | 10375 | 15456 |
