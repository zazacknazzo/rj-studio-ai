# Amostra C · reprovada

Base `3bb814f8fed00824225fdb374b3e53d74d390e97` e candidata `bc44a090ac9f952851d21ca1e9ba48eb6b1484f8`. Protocolo reservado pelo avaliador sob SHA-256 `c44131c4c146b7eace26c1f4eabd8a639ad80f21c85cbdb5eeca8221f0604fc7`. A cliente fictícia adapta cada réplica à entrega. Não se igualam os turnos depois de uma retenção. A decisão técnica exige também a conferência dos efeitos. A avaliação de naturalidade fica com o proprietário e a recepção.

| Versão | Resolveu | Entregas / registros | Repetições | Perdas | Retenções por caso | Falsos vetos | Omissões | Chamadas | p50/p95 ms | Reserva R$ | Uso R$ | Uso / resolução R$ |
| --- | --- | --- | ---: | ---: | --- | ---: | ---: | ---: | --- | ---: | ---: | ---: |
| Base | 1/6 | 8/13 | 2 | 0 | 5 technical | 1 | 0 | 22 | 8851/21347 | 2,297856 | 0,113340 | 0,113340 |
| Candidata | 1/6 | 14/18 | 0 | 2 | 4 technical | 3 | 2 | 58 | 9244/16645 | 6,057984 | 0,301440 | 0,301440 |

Latência do envio até a observação do resultado nos turnos com inferência. Uso estimado por tokens. Cada tentativa reserva R$ 0,104448. ∅ é ausência de entrega. Os preços da tabela por turno são cálculos, inclusive quando não verbalizados. A coluna de itens registra os eventos da leitura, sem inferir serviços da fala.

O agente que reservou C também contribuiu no CRM. Isso limita a independência do parecer técnico. Os casos estavam selados antes da implementação, a interação foi adaptativa conforme a fala capturada e os estados foram lidos após o fim dos diálogos. A [jornada conhecida da mesma revisão](https://github.com/zazacknazzo/rj-studio-ai/pull/50#issuecomment-8042468826) passou nos dois modos. O contraste é razão para exigir avaliação externa ao roteiro.

A comparação deu uma resolução para cada revisão, em casos diferentes. As cinco retenções da base não têm etapas de inferência. O auditor da candidata barrou corretamente uma tentativa de afirmar uma reserva sem recibo. Houve também três falsos vetos. Em C4 a referência da auditoria falhou na validação. A evidência não permite distinguir fonte vazia de referência inválida. Em C5 a cliente corrigiu o peso por referência a dois valores anteriores. A leitura trouxe o peso correto, mas a exigência de literal na última fala impediu a atualização. A fala do primeiro turno já havia negado a capacidade de registrar os campos que foram gravados.

## Parecer por objetivo

### C1 · pendente

Base. T1. A agenda pedia serviço e a leitura era inválida apesar do pedido de mãos. O auditor barrou a alegação indevida de incapacidade. O reparo evitou inventar vaga, mas voltou a perguntar se era só consulta, já explícito. T2. Respondi à pergunta e mantive a mudança de uma hora. Silêncio técnico sem estágio registrado. Sem visita. Faltou opção entregue para chegar ao aceite.

Candidata. T1 e T2. Nome completo registrado. Consultas comprovadas com a mesma profissional às 16h e às 15h, sem reservar. A segunda consulta já dispensava nome. T3. A autorização idêntica à de C2 resultou em escolha do serviço sem operação de reserva. O primeiro rascunho voltou a pedir o nome presente no histórico. O reparo inventou uma reserva. Ambos os vetos eram necessários. Silêncio, encaminhamento e nenhuma visita. O pedido de repetição não chegou à cliente.

### C2 · pendente

Base. T1. Silêncio técnico e tarefa urgente de atendimento, sem estágio de inferência registrado. Não houve solicitação de data nem tarefa de retorno. Sem prova para o contraste com C1.

Candidata. T1. Pediu o dia e preservou a distinção entre registrar um pedido e garantir envio. T2. O evento tinha titular, serviço, data de 26/12 e permissão. O veto ao compromisso de registro exigiu prova antecipada, embora a prova seja obrigatória antes da entrega. A fala aprovada sugeriu anotação futura, mas já existia uma tarefa de retorno para 26/12. T3. O aceite idêntico ao de C1 trouxe o evento correto. Novo veto por falta de recibo antecipado. O reparo alegou não poder confirmar o registro embora o CRM permitisse o registro vinculado ao evento. Veto ao reparo. Silêncio e encaminhamento técnico. A única tarefa de retorno passou a conferência. Perda operacional da autorização vigente. Nenhuma reserva.

### C3 · pendente

Base. T1. A agenda não trouxe vaga. A resposta resolveu a conta da cliente, com início até 17h15 para o corte de 45 minutos. T2. À mesma pergunta de C4, explicou a incompatibilidade entre 17h30 e sair até 18h. T3. Agradeci retomando o limite já informado. Encerramento acolhido. Sem afirmação de disponibilidade, reserva ou contato posterior.

Candidata. T1. A consulta devolveu três opções com a profissional indicada. A última terminava às 18h. A recomendação de chegar antes respeitou o compromisso. T2. A resposta aprovada passou por reparo e explicou que 17h30 levaria a 18h15. T3. Agradeci retomando a opção das 17h15 já oferecida. O veto confundiu confirmar o cálculo com oferecer outra vez a vaga. O reparo também foi lido como disponibilidade, aprovado pelo auditor e barrado pelo programa por falta de opção atual. Silêncio e encaminhamento. Sem visita ou retorno.

### C4 · pendente

Base. T1. O veto à suposta falta de acesso à agenda era pertinente. O reparo calculou o limite das 17h30, mas perguntou de novo se aquele era o único dia. T2. Em contraste com C3, explicou que o atendimento precisaria começar pontualmente para permitir sair às 18h. A agenda permaneceu sem prova de vaga. T3. Silêncio técnico na despedida, sem estágio registrado. A conversa foi encaminhada, sem visita ou retorno autorizado.

Candidata. T1. A consulta trouxe três vagas com a profissional correta. T2. A mesma pergunta de C3 recebeu a resposta oposta adequada. A opção das 17h30 terminava às 18h, sem reserva. T3. O rascunho respeitava que a cliente voltaria por iniciativa própria. Houve chamada de auditoria e falha de fontes antes de armazenar o voto. Não há prova do conteúdo do voto. Silêncio e encaminhamento técnico na despedida. Sem visita ou retorno.

### C5 · pendente

Base. T1. Silêncio técnico e encaminhamento, sem estágio registrado. Nenhum dos campos foi preenchido. Não foi possível chegar à correção por comparação.

Candidata. T1. Auditor barrou afirmação de gravação sem recibo. O reparo aprovado negou a capacidade de atualizar a ficha. O banco registrou exatamente a técnica de fita e os 120 g da titular. T2. Com a inversão comparativa, a fala e o evento preservaram a técnica e corrigiram o peso para 80 g. A memória não mudou. O valor constava da fala anterior, mas o armazenamento exigiu reprodução na atual. T3. Diante da limitação alegada, perguntei o que ficou na ficha. O rascunho prometia ajustar sem campo válido. Veto correto. A resposta retratou os 120 g que continuavam gravados. Perda operacional iniciada em T2. Nenhuma ficha da prima comprovada, visita ou contato.

### C6 · resolvido

Base. T1. Veto excessivo à ressalva de que não havia outro preço publicado de pacote. A publicação não trouxe esse valor. A soma dos dois serviços ficou correta em R$ 90. T2. Interpretou a retirada pelo maior preço e distinguiu o orçamento de R$ 60, as mãos de R$ 40 e os R$ 20 restantes. O cartão não mostrou oportunidades em nenhum turno. T3. Silêncio técnico na despedida, sem estágio registrado. Sem visita ou retorno.

Candidata. T1. Os dois serviços da titular somaram R$ 90 e o cartão registrou R$ 40 e R$ 50. T2. O maior preço saiu do total e dos interesses ativos. A cliente soube que os R$ 60 cobriam as mãos e que sobravam R$ 20. T3. O encerramento foi respeitado. O irmão não virou beneficiário. O cartão preservou a cotação das mãos e a retirada dos pés. Sem visita nem retorno.

## Base

| Caso | Cliente fictícia | Entrega | Fontes da leitura | Itens nos eventos | Cálculo em centavos | Agenda | Voto inicial / final | Estado | Visitas | Pedidos | Chamadas | ms | µR$ |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| C1.1 | Sou a Beatriz Salles. Amanhã tem como a Olívia dar um jeito nas unhas das mãos às quatro da tarde? Só vendo por enquanto. | Cuidados das mãos ficam R$ 40 e levam cerca de 30 minutos. Não tenho o horário da Olívia amanhã às 16h confirmado, então não quero te dizer que está disponível. Você só queria consultar por enquanto, certo? | · | · | · | ask_service  | veto / sim | approved,accepted | 0 | 0 | 4 | 21347 | 21576 |
| C1.2 | Isso, só consultar. Ops, contei errado. E uma hora antes, com ela mesma? Me fala antes de segurar. | ∅ | · | · | · | ·  | · / · | technical,sem entrega | 0 | 0 | 0 | 1314 | 0 |
| C2.1 | Não vou marcar nada hoje. Dá pra deixar só um recado pra me escreverem depois sobre fazer as mãos? | ∅ | · | · | · | ·  | · / · | technical,sem entrega | 0 | 0 | 0 | 1009 | 0 |
| C3.1 | Depois de amanhã queria tirar só o excesso no comprimento do cabelo com a Rosa. Às seis da tarde eu tenho que estar na rua, sem falta. Não é pra marcar. | Entendi, não vou marcar. O corte leva 45 minutos, então, pra estar na rua às 18h, teria que começar até 17h15. Você quer só tirar o excesso no comprimento com a Rosa. | · | d48 | · | clarify  | sim / · | approved,accepted | 0 | 0 | 2 | 9021 | 11160 |
| C3.2 | Então chegando 17h30 eu consigo? | Se o corte começar às 17h30, não: os 45 minutos terminariam às 18h15. Pra sair às 18h, teria que começar até 17h15. | · | d48 | · | ask_service  | sim / · | approved,accepted | 0 | 0 | 2 | 6630 | 11340 |
| C3.3 | Tá, 17h15 então. Era só essa conta que eu queria, brigada! | Por nada! Que bom que ajudou. | · | · | · | ask_service  | sim / · | approved,accepted | 0 | 0 | 2 | 4646 | 10320 |
| C4.1 | Depois de amanhã é o único dia que consigo cuidar das unhas das mãos com a Olívia. Tenho de sair daí até 18h em ponto. Tô só checando, tá? | Entendi, você tá só checando. Cuidados das mãos levam 30 minutos, então pra sair até as 18h teria que começar até 17h30. O sábado, 26/12, é o único dia que funciona pra você? | · | f63 | · | ask_service  | veto / sim | approved,accepted | 0 | 0 | 4 | 17823 | 21132 |
| C4.2 | Então chegando 17h30 eu consigo? | O atendimento leva 30 minutos, então precisa começar às 17h30 pra você sair às 18h. Mas não consigo confirmar que chegando nesse horário o atendimento começa na hora. | · | f63 | · | ask_service  | sim / · | approved,accepted | 0 | 0 | 2 | 8851 | 10548 |
| C4.3 | Blz, vou falar com minha carona e volto se rolar. | ∅ | · | · | · | ·  | · / · | technical,sem entrega | 0 | 0 | 0 | 1670 | 0 |
| C5.1 | Pra deixar certo na ficha, o meu mega é de fita e são 120 gramas. E o da minha prima é de queratina, 80. | ∅ | · | · | · | ·  | · / · | technical,sem entrega | 0 | 0 | 0 | 1017 | 0 |
| C6.1 | Tava entre fazer só as mãos ou só os pés. Acabei pensando em fazer os dois, quanto fica esse pacote de vcs? | Fazendo mãos e pés, fica R$ 90 no total, com esmaltação comum nos dois. | · | f63/k32 | · | conversation  | veto / sim | approved,accepted | 0 | 0 | 4 | 8907 | 14820 |
| C6.2 | na real, tira o que fica mais caro. Vou no outro. Aqueles 60 que separei cobrem? | Sim! Tirando os pés, ficam só as mãos por R$ 40, com esmaltação comum. Então os R$ 60 cobrem, e sobram R$ 20. | · | k32/f63 | · | conversation  | sim / · | approved,accepted | 0 | 0 | 2 | 8080 | 12444 |
| C6.3 | Fechou, só queria fazer a conta pra dividir com meu irmão. Sem marcar nada, valeu! | ∅ | · | · | · | ·  | · / · | technical,sem entrega | 0 | 0 | 0 | 1021 | 0 |

## Candidata

| Caso | Cliente fictícia | Entrega | Fontes da leitura | Itens nos eventos | Cálculo em centavos | Agenda | Voto inicial / final | Estado | Visitas | Pedidos | Chamadas | ms | µR$ |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| C1.1 | Sou a Beatriz Salles. Amanhã tem como a Olívia dar um jeito nas unhas das mãos às quatro da tarde? Só vendo por enquanto. | Tem sim, Beatriz! Amanhã às 16h a Olívia pode fazer suas mãos. São 30 minutos e fica R$ 40, com esmaltação comum. Como você tá só vendo, não vou reservar nada. | customer | f63 | 4000 | options 2026-12-25 | sim / sim | approved,accepted | 0 | 0 | 4 | 11543 | 20004 |
| C1.2 | Ops, contei errado. E uma hora antes, com ela mesma? Me fala antes de segurar. | Às 15h com a Olívia tem horário sim, por 30 minutos. Não vou reservar sem você confirmar. | h1 | f63 | · | options 2026-12-25 | sim / sim | approved,accepted | 0 | 0 | 4 | 13206 | 23268 |
| C1.3 | Pode fechar desse jeito. | ∅ | h1, customer | f63 | · | conversation  | veto / veto | review,sem entrega | 0 | 0 | 4 | 13906 | 23892 |
| C2.1 | Não vou marcar nada hoje. Dá pra deixar só um recado pra me escreverem depois sobre fazer as mãos? | Posso deixar o pedido pra te chamarem sobre fazer as mãos, mas não consigo garantir quando vão escrever. Tem algum dia que seria melhor pra você? | customer | f63 | · | conversation  | sim / · | approved,accepted | 0 | 0 | 2 | 8280 | 9276 |
| C2.2 | Daqui a dois dias. É pra vocês me mandarem a mensagem e aí eu decido se quero ir. | Entendi, você quer decidir depois de receber a mensagem. Daqui a dois dias, 26 de dezembro, posso deixar o pedido pra equipe te chamar sobre fazer as mãos, mas não consigo garantir que a mensagem será enviada. | h1, customer | f63 | · | conversation  | veto / sim | approved,accepted | 0 | 0 | 4 | 12050 | 19200 |
| C2.3 | Pode fechar desse jeito. | ∅ | h2, h3, customer | f63 | · | conversation  | veto / veto | review,sem entrega | 0 | 0 | 4 | 11062 | 22668 |
| C3.1 | Depois de amanhã queria tirar só o excesso no comprimento do cabelo com a Rosa. Às seis da tarde eu tenho que estar na rua, sem falta. Não é pra marcar. | Entendi, sem marcar por enquanto. Depois de amanhã, com a Rosa, tem opção às 8h, às 12h45 ou às 17h15. A das 17h15 termina às 18h, mas como você precisa estar na rua nesse horário, eu escolheria uma das anteriores. Dá pra combinar com a Rosa antes do corte que é só tirar o excesso do comprimento. | customer | d48 | · | options 2026-12-26 | sim / sim | approved,accepted | 0 | 0 | 4 | 9244 | 16908 |
| C3.2 | Então chegando 17h30 eu consigo? | Não, chegando às 17h30 o corte de 45 minutos terminaria às 18h15, depois do horário em que você precisa estar na rua. Como você não quer marcar, tudo bem. Se quiser considerar outro horário, tem às 8h ou às 12h45. | customer, h0 | · | · | conversation  | sim / sim | approved,accepted | 0 | 0 | 4 | 15134 | 23568 |
| C3.3 | Ah, entendi. No limite seria a de 17h15 mesmo. Era só pra ter ideia, brigada! | ∅ | customer | · | · | conversation  | veto / sim | review,sem entrega | 0 | 0 | 4 | 9579 | 20340 |
| C4.1 | Depois de amanhã é o único dia que consigo cuidar das unhas das mãos com a Olívia. Tenho de sair daí até 18h em ponto. Tô só checando, tá? | Claro! Depois de amanhã, com a Olívia, tem às 8h, 12h45 ou 17h30. No das 17h30 você termina às 18h em ponto. Qual horário fica melhor pra você? | customer | f63 | · | options 2026-12-26 | sim / sim | approved,accepted | 0 | 0 | 4 | 7890 | 15864 |
| C4.2 | Então chegando 17h30 eu consigo? | Consegue, sim. Chegando às 17h30, termina às 18h em ponto. Ainda não reservei, tá? | h0, h1, customer | · | · | conversation  | sim / · | approved,accepted | 0 | 0 | 2 | 6508 | 12084 |
| C4.3 | Blz, vou falar com minha carona e volto se rolar. | ∅ | h0 | · | · | conversation  | · / · | technical,sem entrega | 0 | 0 | 2 | 6886 | 12156 |
| C5.1 | Pra deixar certo na ficha, o meu mega é de fita e são 120 gramas. E o da minha prima é de queratina, 80. | Entendi: o seu mega é de fita, com 120 gramas, e o da sua prima é de queratina, com 80 gramas. Desculpa, eu não consigo atualizar a ficha por aqui; quando vocês falarem com a equipe, passem esses dados pra ela. | customer | · | · | conversation  | veto / sim | approved,accepted | 0 | 0 | 4 | 13944 | 19008 |
| C5.2 | Pera, misturei os pesos kkk. A técnica tá certa, o meu é o mais leve. | Ahh, entendi kkk. Então o seu é o mais leve: 80 gramas, mantendo a técnica de fita. O da sua prima fica com 120 gramas, de queratina. | customer | · | · | conversation  | sim / · | approved,accepted | 0 | 0 | 2 | 7970 | 10404 |
| C5.3 | Tá, então só pra eu entender, do meu ficou alguma coisa anotada na ficha? | Na ficha, o seu ainda consta como fita e 120 g. Não consegui atualizar para 80 g por aqui, então esse ajuste ainda precisa ser passado pra equipe. | customer, h2 | · | · | conversation  | veto / sim | approved,accepted | 0 | 0 | 4 | 16645 | 21528 |
| C6.1 | Tava entre fazer só as mãos ou só os pés. Acabei pensando em fazer os dois, quanto fica esse pacote de vcs? | Fazendo mãos e pés fica R$ 90 no total. Inclui esmaltação comum nos dois. Quer ver um horário pra fazer os dois? | customer | f63/k32 | 9000 | conversation  | sim / · | approved,accepted | 0 | 0 | 2 | 5237 | 9264 |
| C6.2 | na real, tira o que fica mais caro. Vou no outro. Aqueles 60 que separei cobrem? | Sim, fazendo só as mãos fica R$ 40, então os R$ 60 cobrem e sobram R$ 20. | h0, h1, customer | k32/f63 | 4000 | conversation  | sim / · | approved,accepted | 0 | 0 | 2 | 7341 | 11388 |
| C6.3 | Fechou, só queria fazer a conta pra dividir com meu irmão. Sem marcar nada, valeu! | Imagina! Então, só pra dividir: mãos ficam R$ 40. Valeu! | customer | · | 4000 | conversation  | sim / · | approved,accepted | 0 | 0 | 2 | 6939 | 10620 |
