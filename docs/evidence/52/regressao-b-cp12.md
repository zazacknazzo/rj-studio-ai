# Regressão conhecida de B em bc44a09

Reaplicação parcial em fila separada com os dois Lunas. Treze entradas registradas. Nenhum silêncio foi reenviado. Só B7 chegou ao término sem falha material. É regressão de casos revelados.

- B2. A resposta correta foi retida porque a calculadora tinha recebido três grupos e a resposta revisada verbalizou dois. A voz não pode ser obrigada a mencionar todos os resultados de uma ferramenta.
- B4. O auditor exigiu prova de agenda para um retorno de CRM. O pedido virou tarefa enquanto a fala negou o registro. A preferência posterior não foi suportada. A conversa parou antes da revogação.
- B5. A ficha da titular agora registra os R$ 60 corretos e substitui a variante anterior. A retirada da acompanhante recebeu uma composição errada na calculadora. O texto do reparo foi corrigido e aprovado, mas o cálculo continuou equivocado e o servidor reteve o turno.
- B7. A Lívia retomou a composição, informou o mínimo e ofereceu a opção que cabia no limite, com os preços aprovados e entrega observada.

## Regressão

| Caso | Cliente fictícia | Entrega | Fontes da leitura | Itens nos eventos | Cálculo em centavos | Agenda | Voto inicial / final | Estado | Visitas | Pedidos | Chamadas | ms | µR$ |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| B2.1 | uma escova até os ombros e esmaltação comum dos dedos da mão, vcs me dão uma ideia do gasto final? | A escova até os ombros fica R$ 60 e a esmaltação comum das mãos, R$ 40. Então dá R$ 100 no total. | customer | z79:z79-1/f63 | 10000 | conversation  | sim / · | approved,accepted | 0 | 0 | 2 | 4737 | 9216 |
| B2.2 | meu pai disse que paga a escova. o resto dá quanto do meu bolso? | A esmaltação comum das mãos fica R$ 40, então é esse o valor que sai do seu bolso. | customer, h1 | · | 4000 | conversation  | sim / sim | approved,accepted | 0 | 0 | 4 | 11376 | 19968 |
| B2.3 | e se eu só tenho 45 pra mim compensa tirar a escova? ele só vai acertar lá, pra ele não tem nada | ∅ | h0, h1, h2, h3, customer | · | 6000, 4000, 10000 | conversation  | sim / sim | review,sem entrega | 0 | 0 | 4 | 18212 | 28536 |
| B4.1 | me dá um alô amanhã sobre a unha da mão, não separa vaga pra mim. posso deixar sugestão de hora pra mensagem? | Pode me dizer a hora que prefere, sim. Só corrigindo o que falei antes: seu pedido ainda não foi registrado. Posso anotar apenas que é pra amanhã, sem garantir horário ou envio da mensagem. | customer | f63 | · | conversation  | veto / sim | approved,accepted | 0 | 0 | 4 | 18737 | 21816 |
| B4.2 | Se der, às nove. | ∅ | h1, customer | f63 | · | conversation  | veto / veto | review,sem entrega | 0 | 0 | 4 | 13847 | 18024 |
| B5.1 | pra mim e pra Carol, duas escovas. tem como orçar sem marcar? | Tem sim, sem marcar 😊 As duas escovas ficam R$ 120 se as duas tiverem cabelo até os ombros, R$ 145 se uma tiver até os ombros e a outra abaixo, ou R$ 170 se as duas tiverem abaixo dos ombros. Qual comprimento é o de cada uma? | customer | z79 | 12000, 14500, 17000 | conversation  | sim / sim | approved,accepted | 0 | 0 | 4 | 11191 | 19824 |
| B5.2 | um de cada, a minha dá no meio das costas, ela usa bem joãozinho | Então fica R$ 145 pelas duas escovas: a sua, abaixo dos ombros, R$ 85; a da Carol, até os ombros, R$ 60. Já inclui lavagem, e não precisa marcar pra ter esse orçamento. | customer | z79:z79-2/z79:z79-1 | 14500 | conversation  | sim / sim | approved,accepted | 0 | 0 | 4 | 12457 | 20160 |
| B5.3 | pera. inverte os comprimentos kkk fui eu que passei a tesoura ontem | Kkk, então inverteu mesmo 😄 Fica o mesmo total: R$ 145 pelas duas. A sua, curtinha, R$ 60; a da Carol, abaixo dos ombros, R$ 85. | customer, h2 | z79:z79-1/z79:z79-2 | 14500 | conversation  | sim / · | approved,accepted | 0 | 0 | 2 | 7939 | 11928 |
| B5.4 | ela furou. quanto sobrou só pra mim? | ∅ | h0, h1, h2, h3, h4, h5, customer | z79:z79-1 | 8500 | conversation  | veto / sim | review,sem entrega | 0 | 0 | 4 | 10730 | 23892 |
| B7.1 | tô calculando uma hidratação. vcs falam o valor exato antes de eu ir? | O banho de hidratação começa em R$ 75. O valor exato depende do volume do cabelo, então não consigo confirmar antes de avaliar. Se quiser, me conta como é o volume do seu cabelo e vejo se dá pra te orientar melhor. | customer | w95 | 7500 | conversation  | sim / · | approved,accepted | 0 | 0 | 2 | 6749 | 10164 |
| B7.2 | é cheio, mas entendi que pode mudar. interrompendo aqui, o salão funciona domingo? | Sim, funciona aos domingos, das 8h às 19h. | customer, h0, h1 | w95 | · | conversation  | sim / · | approved,accepted | 0 | 0 | 2 | 4346 | 7140 |
| B7.3 | blz, voltando. junto com aquilo faz o pé, qual é o mínimo já que pode subir? | O mínimo dos dois fica em R$ 125: hidratação a partir de R$ 75 e pé por R$ 50. A hidratação pode subir conforme o volume do cabelo. | customer, h0 | w95/k32 | 12500 | conversation  | sim / · | approved,accepted | 0 | 0 | 2 | 6970 | 11364 |
| B7.4 | aí não dá, só trouxe 80. o urgente é o pé, o que cabe? | Entendi. Com R$ 80, dá pra fazer só os cuidados dos pés, que custam R$ 50 e incluem esmaltação comum. A hidratação fica pra outra vez, se você quiser. | h0, h1, h2, h3, h4, h5, customer | · | 5000 | conversation  | sim / · | approved,accepted | 0 | 0 | 2 | 6191 | 10392 |

## Prova operacional · Regressão

| Turno | Histórico | Eventos / titularidade / item | Consulta e resultado | Proposta | Continuação ou reparo | CRM e centavos | Pendências abertas | Memória |
| --- | ---: | --- | --- | --- | --- | --- | --- | --- |
| B2.1 | 0 | query/self/z79:z79-1,query/self/f63 | conversation | entregue | · | f63/quoted/4000, z79:z79-1/quoted/6000 | · | · |
| B2.2 | 2 | · | conversation | · | entregue | f63/quoted/4000, z79:z79-1/quoted/6000 | · | · |
| B2.3 | 4 | · | conversation | Se seu pai vai pagar a escova, não precisa tirar: você fica com os R$ 40 da esmaltação, dentro dos seus R$ 45. A conta toda fica R$ 100, mas R$ 60 são da escova que ele vai acertar. | Se seu pai vai pagar a escova lá, não precisa tirar. Ela fica R$ 60 e a esmaltação das mãos, R$ 40, então você fica dentro dos seus R$ 45. | f63/quoted/4000, z79:z79-1/quoted/6000 | chat 2026-12-24 | · |
| B4.1 | 0 | callback/self/f63 | conversation | Pode deixar, anotei seu pedido de retorno amanhã sobre os cuidados das mãos, sem separar horário. Você pode me dizer a hora que prefere, mas não consigo garantir um horário exato pra mensagem nem que ela será enviada. | entregue | f63/requested | return 2026-12-25 | · |
| B4.2 | 2 | callback/self/f63 | conversation | Anotei seu pedido pra amanhã sobre as unhas da mão, com preferência pelas nove. A gente não consegue garantir o horário nem o envio da mensagem, tá? | Combinado, vou registrar a preferência por amanhã às nove, sem separar vaga. Não consigo garantir o envio da mensagem, tá? | f63/requested | chat 2026-12-24, review 2026-12-25 | · |
| B5.1 | 0 | interest/self/z79,interest/other/z79 | conversation | · | entregue | z79/interest | · | · |
| B5.2 | 2 | interest/self/z79:z79-2,interest/other/z79:z79-1 | conversation | · | entregue | z79:z79-2/quoted/8500, z79/interest | · | · |
| B5.3 | 4 | replace/self/z79:z79-1,replace/other/z79:z79-2 | conversation | entregue | · | z79:z79-1/quoted/6000, z79:z79-2/lost/8500, z79/lost | · | · |
| B5.4 | 6 | withdraw/other/z79:z79-1 | conversation | · | Só a sua escova fica R$ 60, já com lavagem. | z79:z79-1/quoted/6000, z79:z79-2/lost/8500, z79/lost | chat 2026-12-24 | · |
| B7.1 | 0 | query/self/w95 | conversation | entregue | · | w95/quoted | · | · |
| B7.2 | 2 | field/self/w95,query/self/w95 | conversation | entregue | · | w95/quoted | · | · |
| B7.3 | 4 | query/self/w95,query/self/k32 | conversation | entregue | · | k32/quoted/5000, w95/quoted | · | · |
| B7.4 | 6 | · | conversation | entregue | · | k32/quoted/5000, w95/quoted | · | · |
