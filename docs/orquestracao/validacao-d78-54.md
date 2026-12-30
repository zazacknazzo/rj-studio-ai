# D78 · Validação com dois Lunas reais · #54 e #60

29/12/2026. A pedido de Isaac, validamos com até US$ 1 adicional de API a revisão `68b49ef3a2022a2c220dd6161d3a0068df83cb82` do [PR #66](https://github.com/zazacknazzo/rj-studio-ai/pull/66), posterior à [D77](correcoes-d77-54.md). Só avaliação de desenvolvimento. O código e os prompts permaneceram congelados. Duas funções reais de GPT-6 Luna, com armazenamento da API desativado, ficha e Agenda fictícias em PostgreSQL descartável e entrega por captura local. Sem WhatsApp, amostra independente, publicação ou produção.

## O que passou

- De 111 conversas em 38 famílias de situações, 102 chegaram ao fim com resposta em cada turno previsto, oito pararam no primeiro silêncio e uma foi cortada pelo orçamento. Revisamos os 483 turnos concluídos e as 475 respostas entregues.
- 104 alterações na Agenda. Foram 52 reservas, 14 remarcações, 29 cancelamentos totais, 7 parciais e 2 confirmações de presença. Nenhuma gravação sem mensagem, duplicação ou alteração divergente identificada. Os textos entregues corresponderam integralmente às propostas aprovadas. Conferimos os pareceres, registros anteriores e posteriores e recibos.
- Nenhuma alteração nos 39 turnos de consulta ou recuo verificados antes do aceite no grupo G. A rodada incluiu seis disputas de vaga, dez reentregas de evento e duas interrupções. Em um caso inédito, a segunda leitura barrou uma remarcação cuja saída ficaria 15 minutos além do limite.
- No caso de desistência seguida de nova reserva, a ficha manteve o primeiro interesse encerrado e a nova visita foi gravada uma única vez. Os quatro pedidos repetidos tiveram confirmação sem duplicação. A dúvida sobre desconto, a troca de serviço, a leitura da última visita e a consulta de lista vazia receberam respostas úteis nos roteiros anteriores.

## Comparação dirigida

Repetimos 28 roteiros da D77 com as mesmas mensagens, estado inicial e interferências previstas. Os dois Lunas responderam de novo, sem acesso ao resultado esperado nem às avaliações anteriores. Os roteiros que antes travavam puderam avançar. Isso altera a quantidade de turnos comparáveis.

| Medida | D77 | D78 |
| --- | ---: | ---: |
| Conversas respondidas até o fim | 17 | 26 |
| Turnos observados | 103 | 124 |
| Sem resposta | 11 | 2 |
| Bloqueios indevidos | 6 | 0 |
| Respostas com erro ou omissão | 7 | 5 |
| Pares consecutivos com o primeiro nome nas duas respostas | 14 de 66 | 0 de 94 |
| Pares com emoji em comum | 0 de 66 | 5 de 94 |
| Conversas com suspensão de contato iniciada em turno respondido e ainda presente ao fim | 5 | 5 |

Nos 103 turnos comuns, nove dos onze silêncios tiveram resposta. Os dois restantes envolveram pedidos de dados de terceiros. Entre as sete respostas com erro ou omissão anterior, quatro deixaram de apresentar erro no turno correspondente. Outros erros apareceram. As contagens de nome e emoji são análises posteriores, sem intervenção na fala.

Nos 83 roteiros inéditos, houve 359 turnos, 353 respostas, 78 alterações de Agenda, seis silêncios e sete respostas com erro ou omissão. Foram 76 jornadas completas. Uma terminou por limite da rodada após duas mensagens respondidas e duas chamadas de planejamento para o cancelamento seguinte, fora dos turnos completos.

## O que continua pendente

- Entre os oito silêncios, quatro resguardaram dados de terceiros sem resposta de recusa. Um reteve alternativas incompatíveis com o horário exigido. Três foram falsos bloqueios inéditos, ao pedir uma segunda visita, retirar o aceite após bloqueio do cartão e recusar contatos futuros. A recusa comercial foi registrada apesar da falta de resposta.
- 12 das 475 respostas entregues apresentaram erro ou omissão. Entre os casos, chamar dois serviços de duas visitas, negar uma consulta que havia ocorrido, tomar o limite de saída como hora do compromisso, omitir um valor relevante e prometer verificar uma foto sem capacidade de ler imagens.
- Houve 10 achados de ficha e 47 observações de experiência, com sobreposição possível. A ficha ainda pode suspender contato em divergências de leitura de agenda. A repetição do nome caiu nos roteiros conhecidos, mas ainda se repetem aberturas e emojis. A recuperação automática de uma leitura truncada não foi acionada e permanece com evidência apenas local.
- Trata-se de amostra dirigida de desenvolvimento. Não certifica o comportamento no salão. Recomenda-se tratar os bloqueios, a distinção entre visita e serviço, o estado das ofertas e os efeitos comerciais antes da avaliação independente. Salon Soft continua oficial.

## Encerramento

Foram 1.973 chamadas medidas, 987 de atendimento e 986 de revisão. Uso estimado pelo consumo informado pela API de US$ 0,995738085, sem cobrança incerta. A diferença de US$ 0,004261915 ficou abaixo do máximo por nova chamada de US$ 0,004608. Ledger SHA-256 `94aea3830355df4736b9262212c22502ccacf184290f3037fde3e2fe1bfd3121`. Não houve aumento de limite ou extensão automática.

O relatório local preserva cada mensagem e permite comparar o turno anterior nos roteiros repetidos. Conferimos os 483 registros e 94 observações dos dois CSVs contra o relatório e testamos a navegação em 320, 390, 768 e 1.280 pixels. A ordem de gasto está encerrada. Não houve alterações de produto nesta rodada.
