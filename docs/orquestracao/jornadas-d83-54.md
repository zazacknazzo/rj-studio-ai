# D83 · Cancelamento, prazo de saída e aceite de uma visita

30/12/2026 · #54 e #60 · [PR #66](https://github.com/zazacknazzo/rj-studio-ai/pull/66) em rascunho · [Alterações desde D82](https://github.com/zazacknazzo/rj-studio-ai/compare/82db949...7cd6e1b)

## Ordem e decisão

Isaac autorizou até US$ 3 de API para resolver os três problemas e validar jornadas completas com os dois GPT-6 Luna. A ordem de desenvolvimento foi encerrada. O teto foi compartilhado por todas as etapas e não incorpora sobras anteriores. Foram usados US$ 2,979795930 medidos e até US$ 2,993619930 incluindo 3 chamadas sem medição, cada uma contabilizada pelo máximo de US$ 0,004608.

A intervenção se restringiu às instruções em free_reply.py e free_cancel.py. A comparação estrutural com 82db949 confirmou que o restante do código permaneceu idêntico. Os Lunas continuam escolhendo a linguagem. Sem reescrita, corte por tamanho ou reconhecimento de palavras para decidir a fala. As restrições de autorização, concorrência, privacidade e recibo permanecem.

- Diferenciar o recibo inicial, a pergunta sobre um cancelamento passado e a lista atual de visitas. O alvo deve ser citado sem incorporar a ordem inteira. Na revisão independente da intenção, os dados ocultos de propósito não provam omissão.
- Distinguir término estimado, limite de saída, tempo de trajeto e evento externo. A previsão anterior não se torna parte obrigatória do recibo.
- Usar a chegada do conjunto e a última sequência escolhida. Reservar a visita toda pode ser compatível com etapas sucessivas. Uma condição expressa de simultaneidade exige tratamento próprio.

## Evidência e limites

Os testes usaram conversas fictícias, banco descartável por jornada e entrega local. Houve 2516 chamadas de atendimento e 2516 de revisão. Cada registro foi conferido contra os pedidos, as duas leituras, o comprovante e o texto que chegou ao simulador. Revisores por grupo classificaram separadamente os problemas de voz. Uma jornada concluída chegou ao fim do roteiro e pode ter erros.

| Etapa | Concluídas | Entregas | Alterações | Chamadas | US$ medidos | Sem medição |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| D83 | 78/81 | 374/377 | 68 | 1548 | 0,891158920 | 0 |
| D83b | 86/93 | 421/428 | 77 | 1766 | 1,051514975 | 0 |
| D83c | 29/44 | 177/181 | 27 | 762 | 0,461065735 | 1 |
| D83d | 17/24 | 103/105 | 18 | 435 | 0,265739850 | 1 |
| D83e | 20/21 | 99/100 | 20 | 421 | 0,246568985 | 0 |
| D83f | 3/5 | 18/20 | 2 | 84 | 0,053543970 | 1 |
| D83g | 1/1 | 4/4 | 1 | 16 | 0,010203495 | 0 |
| Total | 234/269 | 1196/1215 | 213 | 5032 | 2,979795930 | 3 |

Os 99 roteiros distintos foram repetidos em versões sucessivas. Houve 19 turnos sem entrega e 16 interrupções adicionais de roteiro ao parar lotes por falta de medição. Foram 122 reservas, 53 cancelamentos totais, 19 parciais, 12 trocas e 7 confirmações. Nenhuma alteração sem autorização ou sem resposta observada. Isso não exclui omissões de operações solicitadas.

1. D83, 6a3e2fd. As três jornadas originais completaram. Casos novos expuseram divergências na identificação do alvo e no aceite depois de inverter a ordem.
2. D83b, b8362f9. As 81 jornadas voltaram desde o início e houve 12 variações. Os cancelamentos melhoraram. Em 366 pares, repetições passaram de 36 para 60. Por isso simplificamos a escrita e o planejamento. Uma versão de trabalho excedeu o espaço do histórico longo. Corrigida antes dos testes reais seguintes.
3. D83c, 7fe5313, e D83d, 5c66aa2. Os lotes pararam por chamadas sem retorno de uso. Os 11 casos cortados em C reiniciaram em D. Os 5 cortados em D reiniciaram em E. Dos 75 roteiros pretendidos para essas verificações, priorizamos os problemas observados e as repetições dentro do teto. Os 75 não foram executados juntos em uma revisão. Houve dois cancelamentos bloqueados em D. Uma oferta de cancelamento foi registrada como apresentada mesmo sem convite explícito em F145. Nenhuma baixa indevida ocorreu.
4. D83e, 510efb7. Foram 20/21 jornadas concluídas, 99/100 respostas e 20 operações. F145 e F831 cancelaram corretamente. Nos 93 pares contra D83b, repetições caíram de 21 para 11 e excessos de 20 para 9. Houve saída espontânea em N065 e um aceite sem execução em N821. Em D830 houve repetição da previsão após o aceite, classificada como excesso em condição ainda ativa.
5. D83f, 875b046. F145 confirmou a baixa uma única vez e respondeu à consulta sem listar o passado. N065 informou o limite sem inventar a hora do compromisso e não repetiu o término ao reservar. N841 não marcou simultaneidade. N821 e N843 pararam antes de gravar por prazo. Os 18 textos entregues tiveram duas repetições, três excessos e nenhuma saída sem pedido.
6. D83g, 7cd6e1b. Última mudança apenas no planejamento para distinguir a preferência de horário e a hora do conjunto. Com o saldo, repetimos a jornada completa de N821. Aceite reconhecido de primeira. Uma única reserva às 14h, com corte às 17h30. Previsão somente a pedido. A pergunta final sobre quem atenderia recebeu a profissional correta e repetiu os horários do recibo sem necessidade. Os outros casos não foram repetidos no último commit.

A validação final é estreita. Reavaliar especificamente a inversão de ordem, vetos inconsistentes, repetição de prazos em recibos, possíveis suspensões de contato após vetos e o tempo restante para redigir depois de uma segunda leitura. Não reabrir gastos sem nova ordem.

## Qualidade e operação

Na revisão final, testes rápidos 2.749 aprovados, 372 pulados. PostgreSQL 206 aprovados. Ruff e formatação aprovados. Consultar [Agenda Linux](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52679999563) e [Telnyx offline](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52679999554). Relatório local Livia-jornadas-D83.html e ZIP com tabelas.

Sem WhatsApp, amostra independente, produção ou merge. Salon Soft continua oficial. O teste de desenvolvimento não constitui homologação para o RJ Studio.

## SHA-256 dos registros de uso

- D83 · `9d42efa201c198810e12578f31905e47f6c83accd14a54c6d32b21c78f3a6657`
- D83b · `aa58fe6a3069cf463a5ac9d364c06f7ab57a0e00a223bb8008724bfd97523ca7`
- D83c · `7bf45c91b2c5f11e41b299852f1d377235084da93c2210149197094c190d2631`
- D83d · `303ec036f7d58973960df4074f7afb47e09c1643dd433ced4b835a4fdb65a062`
- D83e · `805e1eb6206e12773fbb05be02dc7fc240c2060bb075803df748e5efe96037eb`
- D83f · `74bd62ab89d6a1275530adf8709a2a47597c2928b01b3ac897e69b31d02fa8b4`
- D83g · `22a7c29f1827944484e17b89526c1c468ba994635ea9082753603e1cf8d08fea`
