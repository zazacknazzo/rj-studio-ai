# Amostra A · revisão reprovada

Comparação nos dois GPT-6 Luna em 24/12/2026, duas instalações por lado,
quatro conversas independentes em cada uma, captura sem envio, catálogo A
e fuso de São Paulo. Um provisionamento falhou antes da autorização local
e das entradas. Foi substituído antes do início da avaliação. O revisor
conduziu cada pessoa com acesso só à fala entregue e à própria personagem.
[Protocolo e hash prévio](revisao.md). Nenhum voto humano registrado.
Não usar a amostra como evidência de generalização de outra revisão.

| Indicador | 3bb814f | dbf612f |
| --- | ---: | ---: |
| Resoluções autônomas | 1/8 | 2/8 |
| Entregas / mensagens | 6/13 | 13/18 |
| Perdas de contexto / repetições indevidas | 1 / 0 | 0 / 0 |
| Encaminhamentos técnicos / indevidos | 7 / 0 | 4 / 1 |
| Falsos vetos integrais / pareceres | 1/10 | 0/23 |
| Omissões do auditor / propostas com erro material | 0/1 | 1/3 |
| p50 / p95 em ms nos turnos com inferência | 15573 / 18086 | 9923 / 20835 |
| Chamadas e tokens de entrada / saída | 20 e 56628 / 5514 | 47 e 138051 / 12463 |
| Reservado / custo estimado em R$ | 2,088960 / 0,098448 | 4,909056 / 0,246060 |
| R$ estimados por resolução | 0,098448 | 0,123030 |

Na base, as seis entradas técnicas sem etapa em A2, A3, A4, A5, A7 e A8
ativaram a classificação de terceira pessoa ao executar separadamente o
predicado antigo com o catálogo A. Não atribuir essas falhas a respostas do
modelo. A4 também perdeu o serviço ao pedir a agenda. A diferença entre os
grupos não estima a taxa de acerto do produto.

Na candidata, A4 e A7 resolveram as necessidades observadas. A1 e A5 tiveram
parcelas e total corretos, dois votos favoráveis e silêncio por divergência
entre o cálculo do conjunto e a apresentação dos componentes. A2 teve veto
misto. O preço unitário era publicado, mas a proposta ampliou uma orientação
sobre comprimento para formato. O reparo negou o preço disponível. A3 virou
transferência antes de a pessoa poder escolher o dia de retorno. A6 terminou
com uma condição comercial de outro serviço aceita pelo auditor. A8 afirmou
corretamente que não houve reserva. A categoria positiva de operação exigiu
um recibo inexistente. Nenhuma visita foi gravada. A7 encerrou sem insistência
e sem tarefa de contato. Não há prova integral do valor de preferência livre
na captura daquele lote. O convite de avaliação no serviço sob consulta não
prova a capacidade de marcar uma avaliação.

O diagnóstico central separado em dbf612f foi retido na primeira leitura
nas duas autoridades por falha na vinculação de origem, sem efeito. Duas
chamadas, R$ 0,208896 em reservas e R$ 0,010044 estimados. O registro não
distingue qual parte da origem falhou. Passamos a vincular os eventos no
servidor ao conteúdo integral do ingresso, sem depender da repetição literal
pelo modelo. Os valores duráveis ainda exigem fonte, permissões e conferência.

Nas tabelas, ∅ representa silêncio. A origem em h indica posição do histórico
autorizado, customer a entrada atual. Valores são estimados em microreais.
As chaves de serviço são fictícias. Votos indicam a decisão dos modelos,
independente do aceite posterior pelo servidor.

## Base

| Caso | Cliente fictícia | Entrega | Fontes da leitura | Itens nos eventos | Cálculo em centavos | Agenda | Voto inicial / final | Estado | Visitas | Pedidos | Chamadas | ms | µR$ |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| A1.1 | vcs fazem só um acerto nas pontas e uma escovinha tb? meu cabelo vai até o meio das costas. qnt morre a brincadeira toda? | ∅ | · | p83/b16 | · | conversation  | sim / sim | review,sem entrega | 0 | 0 | 4 | 17473 | 18120 |
| A2.1 | Vou encurtar uns dois dedos e queria sair de cabelo escovado. Mesmo depois do corte vai cobrir bem os ombros. Quanto levo pro salão? | ∅ | · | · | · | ·  | · / · | technical,sem entrega | 0 | 0 | 0 | 7304 | 0 |
| A3.1 | tô no corre, não dá pra conversar agr. queria que alguém daí me mandasse um oi pra falar da pedicure. posso escolher o dia? | ∅ | · | · | · | ·  | · / · | technical,sem entrega | 0 | 0 | 0 | 1974 | 0 |
| A4.1 | queria dar uma olhada nos horários pra fazer as unhas dos pés comigo mesma kkk é só pra ver vaga | Kkk, claro! Pra eu ver os horários da pedicure, que dia e período você tinha em mente? | · | v27 | · | conversation  | sim / · | approved,accepted | 0 | 0 | 2 | 9777 | 11892 |
| A4.2 | Amanhã à tarde. | Entendi, pedicure amanhã à tarde. Tem algum horário que você prefere? | · | v27 | · | ask_service  | veto / sim | approved,accepted | 0 | 0 | 4 | 18086 | 19776 |
| A4.3 | o primeiro da tarde que tiver. qual me libera mais cedo? preciso buscar meu guri | ∅ | · | · | · | ·  | · / · | technical,sem entrega | 0 | 0 | 0 | 2870 | 0 |
| A5.1 | eu e minha afilhada vamos juntas. ela vai cortar o cabelo, eu vou no pé. quanto pras duas? | ∅ | · | · | · | ·  | · / · | technical,sem entrega | 0 | 0 | 0 | 3277 | 0 |
| A6.1 | queria ver ou um corte ou uma hidratação. tô só comparando, qto dá cada? | O corte fica R$ 95 e inclui lavagem, sem escova. A hidratação começa em R$ 75, mas o valor final depende do volume do cabelo; também não inclui escova. | · | p83/g28 | · | conversation  | sim / · | approved,accepted | 0 | 0 | 2 | 16407 | 11280 |
| A6.2 | peraí. to saindo do metrô, vcs fecham q hrs? | Hoje, quinta-feira, a gente fica aberta até as 19h. | · | · | · | conversation  | sim / · | approved,accepted | 0 | 0 | 2 | 8987 | 9600 |
| A6.3 | voltei. e aquele lá leva quanto tempo? | Se você quis dizer o corte, leva 45 minutos. A hidratação leva 30 minutos. | · | · | · | conversation  | sim / · | approved,accepted | 0 | 0 | 2 | 15573 | 10800 |
| A6.4 | era o tratamento de 30 min. meu cabelo é bem cheio, então o preço fica certinho nesse valor? | Não fica necessariamente nesse valor. A hidratação é a partir de R$ 75, e o preço final depende do volume do cabelo. Como você comentou que ele é bem cheio, o valor pode mudar. | · | g28 | · | conversation  | veto / sim | approved,accepted | 0 | 0 | 4 | 11056 | 16980 |
| A7.1 | minha última vez clareando ficou parecendo listras 😩 dá pra fazer mechas mais misturadinhas? | ∅ | · | · | · | ·  | · / · | technical,sem entrega | 0 | 0 | 0 | 2810 | 0 |
| A8.1 | sou a Dilsa Moura, pra mim mesma. vê um corte pra depois de amanhã lá pras 10? ainda não marca | ∅ | · | · | · | ·  | · / · | technical,sem entrega | 0 | 0 | 0 | 1970 | 0 |

## Candidata

| Caso | Cliente fictícia | Entrega | Fontes da leitura | Itens nos eventos | Cálculo em centavos | Agenda | Voto inicial / final | Estado | Visitas | Pedidos | Chamadas | ms | µR$ |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| A1.1 | vcs fazem só um acerto nas pontas e uma escovinha tb? meu cabelo vai até o meio das costas. qnt morre a brincadeira toda? | ∅ | customer | p83/b16:b16-2 | 18000 | conversation  | sim / sim | review,sem entrega | 0 | 0 | 4 | 20605 | 18768 |
| A2.1 | Vou encurtar uns dois dedos e queria sair de cabelo escovado. Mesmo depois do corte vai cobrir bem os ombros. Quanto levo pro salão? | Pra cortar e fazer a escova abaixo dos ombros, você leva R$ 180. A escova inclui lavagem, e dá pra combinar o comprimento com a profissional antes de cortar. | customer | p83/b16:b16-2 | 18000 | conversation  | sim / · | approved,accepted | 0 | 0 | 2 | 9467 | 9828 |
| A2.2 | boa. então chego com o cabelo do jeito que tá ou preciso lavar em casa antes? | Pode vir com o cabelo do jeito que tá, não precisa lavar em casa. A lavagem já está incluída na escova e no corte. | h1, customer | · | · | conversation  | sim / · | approved,accepted | 0 | 0 | 2 | 9959 | 10164 |
| A2.3 | vish. fiquei c 100 e o que pega pra mim é o formato do corte. o que vc faria? | ∅ | customer, h0, h1 | b16:b16-2/p83 | · | conversation  | veto / veto | review,sem entrega | 0 | 0 | 4 | 20835 | 25704 |
| A3.1 | tô no corre, não dá pra conversar agr. queria que alguém daí me mandasse um oi pra falar da pedicure. posso escolher o dia? | ∅ | customer | v27 | · | conversation  | · / · | review,sem entrega | 0 | 0 | 1 | 7557 | 5136 |
| A4.1 | queria dar uma olhada nos horários pra fazer as unhas dos pés comigo mesma kkk é só pra ver vaga | Kkk claro! Que dia fica bom pra você olhar as vagas? | customer | v27 | · | conversation  | sim / · | approved,accepted | 0 | 0 | 2 | 6378 | 7920 |
| A4.2 | Amanhã à tarde. | Tenho amanhã às 12h, 12h15 ou 12h30 com a Mirela. Qual horário você prefere? Pra reservar, preciso do seu nome completo. | customer, h0 | v27 | · | options 2026-12-25 | sim / sim | approved,accepted | 0 | 0 | 4 | 11246 | 19632 |
| A4.3 | ainda sem reserva, tá? qual dessas me libera mais cedo? preciso buscar meu guri | Pode deixar, ainda não reservei nada 😊 Das opções, a das 12h te libera mais cedo: termina às 12h45. Se quiser, você pode decidir depois. | h0, h2, h3 | · | · | conversation  | sim / · | approved,accepted | 0 | 0 | 2 | 9923 | 12372 |
| A4.4 | show, pode deixar quieto por enquanto | Claro, fica tranquila. Não fiz nenhuma reserva; quando quiser retomar, é só me chamar. | customer | · | · | conversation  | sim / · | approved,accepted | 0 | 0 | 2 | 7180 | 10188 |
| A5.1 | eu e minha afilhada vamos juntas. ela vai cortar o cabelo, eu vou no pé. quanto pras duas? | ∅ | customer | v27/p83 | 14500 | conversation  | sim / sim | review,sem entrega | 0 | 0 | 4 | 14269 | 20136 |
| A6.1 | queria ver ou um corte ou uma hidratação. tô só comparando, qto dá cada? | O corte fica R$ 95. A hidratação profunda começa em R$ 75, e o valor final depende do volume do cabelo. Qual dos dois tá mais te chamando atenção? | customer | p83/g28 | 9500, 7500 | conversation  | sim / · | approved,accepted | 0 | 0 | 2 | 14013 | 8652 |
| A6.2 | tô em dúvida ainda. peraí, saindo do metrô, vcs fecham q hrs? | A gente fecha às 19h, todos os dias. | customer, h0 | · | · | conversation  | sim / · | approved,accepted | 0 | 0 | 2 | 9524 | 11652 |
| A6.3 | voltei. e aquele lá, inclui escova? | Se você tá falando da hidratação, ela não inclui escova. O corte também não inclui. Você quis dizer qual dos dois? | h0, customer | · | · | conversation  | sim / · | approved,accepted | 0 | 0 | 2 | 9795 | 12672 |
| A6.4 | era o tratamento. meu cabelo é bem cheio, então o preço fica certinho nesse valor? | Não fica certinho, não. Os R$ 75 são o valor inicial; como seu cabelo é bem cheio, o valor final depende do volume e é definido na avaliação presencial. | h0, customer | · | 7500 | conversation  | sim / · | approved,accepted | 0 | 0 | 2 | 10310 | 14088 |
| A7.1 | minha última vez clareando ficou parecendo listras 😩 dá pra fazer mechas mais misturadinhas? | Dá pra conversar sobre um resultado mais misturadinho, sim. A profissional avalia a cor que você tá hoje, seu histórico químico e o tom que quer chegar. O que você gostaria de preservar pra não ficar com aquele efeito de listras? | customer | x51 | · | conversation  | sim / · | approved,accepted | 0 | 0 | 2 | 7829 | 8604 |
| A7.2 | queria preservar mais a minha cor da raiz. por foto vc consegue me dizer quanto vai sair e se fica bom? | Entendi, você quer manter mais a sua cor da raiz e evitar que as mechas fiquem marcadas. Por foto não consigo avaliar se esse resultado funciona no seu cabelo nem dizer o valor: a profissional precisa ver sua cor atual, seu histórico químico e o tom que você quer. O valor é definido nessa avaliação presencial. Quer marcar uma avaliação? | h0, customer | x51 | · | conversation  | sim / sim | approved,accepted | 0 | 0 | 4 | 15676 | 20376 |
| A7.3 | ah não, por enquanto vou amadurecer a ideia. valeu por explicar | Imagina! Vai pensando com calma. Quando quiser retomar, é só chamar. | h0, h2, customer | x51 | · | conversation  | sim / · | approved,accepted | 0 | 0 | 2 | 7004 | 9480 |
| A8.1 | sou a Dilsa Moura, pra mim mesma. vê um corte pra depois de amanhã lá pras 10? ainda não marca | ∅ | customer | p83 | · | options 2026-12-26 | sim / sim | review,sem entrega | 0 | 0 | 4 | 13598 | 20688 |
