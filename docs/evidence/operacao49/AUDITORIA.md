# Reteste da auditoria independente · missão 49

[Conversas completas, falhas e notas](CONVERSAS.md) · [Decisão](../../decisions/0046-conversa-e-prova.md) · [Testes](../../../tests/test_agenda_fluency49.py) · [Roteiros](../../../checks/livia/conversations49.py)

**Para avaliação privada.** O Salon Soft continua oficial. A amostra ainda
mostra respostas artificiais, inclusive confirmações longas e uma resposta
sobre corte a uma pergunta sobre venda de esmalte. Os resultados pagos são
das respectivas revisões, antes dos últimos ajustes. Cada conversa parou no
primeiro bloqueio. O não envio e a ausência de escrita foram conferidos
separadamente. Não medir o desempenho editorial pelas respostas programadas.

## Provas no PostgreSQL e no painel isolado

| Caso | Base 355d8d7 | Resultado após as correções |
| --- | --- | --- |
| Escova às 13h, corte às 14h | O aceite de 14h gravou a chegada às 13h, versão 1. | Sem visita ou recibo antes do aceite das 13h. Reabertura do painel e repetição preservaram uma visita. Na mudança para 16h, aceitar a etapa das 17h manteve a original. O aceite das 16h gerou a versão 2 da mesma visita. Dois recibos de visita no total. |
| Luzes, escova recusada e retorno | Duas oportunidades e duas tarefas. | Só luzes, uma tarefa. Com corte recusado, só escova. Com luzes incertas, só corte. O pedido de retorno em outra frase continua válido. |
| Corte às 14h com Helena | A consulta armazenou 14h, 14h15 e 14h30 e exigiu a lista literal. | Uma escolha. A frase curta com data relativa passou. Trocar profissional, dia ou horário falhou. A tentativa de escolher 14h15 não reservou. |
| Faixa em mensagens separadas | Depois das 15h virou 15h em ponto. | Primeira oferta às 15h15 na grade de teste. Pedido sem correspondência mostrou opções e preservou a ausência de visita. |
| Ficha, orçamento e memória | Pergunta em continuação podia perder o serviço e o histórico. | Busca revalidada na origem e cotação confirmada por captura. Quem apenas agradeceu não ganhou visita. |
| Reinício do Mac | Cópia nova, sem usar a massa anterior. | Com cliente fictícia, zero recibos após preço e agradecimento. Uma reserva de corte com Helena às 15h após aceite. Reinício do painel e do PostgreSQL manteve uma visita, versão 1, um recibo e 12 mensagens na mesma ficha. |

Na base, a seleção nova de 16 casos falhou em 12. A seleção ampliada passou
em **23 de 23** na [revisão 566a9cf](https://github.com/zazacknazzo/rj-studio-ai/commit/566a9cfe0997ceb0b5336e7aa2b857860f5086d8).
A CI inclui a seleção pelo padrão test_agenda*.py. A janela de execução e a
contagem dos demais testes constam do PR. São conjuntos sobrepostos.

## Três leituras do atendimento

No diagnóstico, uma expressão de finalidade foi confundida com pessoa, uma
cotação com dois serviços foi retida e uma continuação perdeu a memória. No
reteste, a resposta sobre a venda de esmalte perdeu o assunto, a oferta sem
vaga exata não foi entregue e a remarcação parou em vez de esclarecer a
chegada. O auditor rejeitou o próprio convite para reservar, embora fosse
permitido. O modelo também repetiu condições e fez perguntas em bloco.
Os textos não foram reescritos para publicação.

Em 566a9cf, o roteiro gratuito de confirmação percorreu 22 entradas em
cinco diálogos. Os dois Lunas foram substituídos por respostas controladas.
A cliente passou de 9h para 14h só após aceitar o início de cada conjunto.
A ficha manteve apenas luzes com retorno. O fragmento com a profissional
passou de interesse a cotação de corte, sem reserva. O episódio goiaba
chegou novamente à conversa. A consulta das 18h45 indicou vagas no dia
seguinte. O teste de contrato exerce também as redações curtas que antes
foram retidas. Isso não demonstra o que o modelo escolherá dizer.

A confirmação com modelos reais em 566a9cf parou depois de 18 entradas.
Com 44 chamadas, só sobraram três das 47 possíveis. O ensaio exige margem
para quatro antes de qualquer turno. Ficaram sem execução paga o agradecimento
de Pressa e o caso Limite. O bloqueio anterior já havia interrompido a consulta
após a remarcação. Das 22 entradas previstas, quatro não rodaram. Não houve repetição.

* Na visita dupla, a cliente mencionou o segundo horário duas vezes. Em ambas
  as ocasiões a pergunta de esclarecimento foi entregue. A primeira reserva
  só ocorreu com o aceite das 9h. A mudança só ocorreu com o das 14h.
  Depois disso a visita passou à versão 2, mas a cliente não recebeu a
  confirmação. O auditor apontou corretamente que o estado não provava
  qual operação havia ocorrido. O atendimento ficou para a recepção.
* O esmalte goiaba permaneceu em contexto. Faltou ajudar com a escolha do tom.
  O estoque desconhecido não foi inventado. O início ainda presumiu cabelo.
* Uma fala espontânea com preço passou pela auditoria. A oportunidade só
  virou cotação um turno depois. A escova recusada nunca entrou e houve uma
  única tarefa de retorno.
* A consulta fragmentada produziu só a opção exata. O convite foi aceito
  pelo auditor. A pergunta sobre preço não reservou o horário.

A revisão posterior preserva a operação no recibo e reconhece a cotação
espontânea auditada. Foram usados testes de contrato, repetição e entrega
no PostgreSQL. Não houve quarta rodada paga. Não extrapolar as taxas para
essa revisão nem somar os resultados como se fossem de uma única versão.

| Revisão | Diálogos | Resolvidos | Naturalidade integral | Capturas | Chamadas | Estimativa |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| fc80b54 | 12 | 5/11 | 0/11 | 29/35 | 72 | R$ 0,219804 |
| 75859de | 12 | 7/11 | 2/11 | 38/41 | 94 | R$ 0,291120 |
| 566a9cf | 4 | 1/3 | 0/3 | 17/18 | 44 | R$ 0,163872 |

Total desta continuação de 210 chamadas, 84 respostas em 94 entradas,
16 correções e R$ 0,674796 estimados pelos tokens. A reserva conservadora
somou R$ 21,934080 nos tetos de 10, 10 e 5 reais. Estes limites não são a
fatura. A sessão pessoal tem controle independente. Duas retenções por
terceiros foram previstas. As oito restantes são falhas do atendimento.
O relatório expõe somente a massa fictícia e os resultados pertinentes.

## Como avaliar no Mac

Abrir **Lívia · Avaliar**. Ler uma conversa completa, conferir a ficha ao
longo da troca e marcar a primeira resposta que mudaria. Em **Testar a Lívia**
usar somente dados fictícios. O painel pessoal tem uma agenda e um catálogo
próprios. O operador usa a sessão privada de teste com teto isolado de R$ 5.
O conteúdo é processado pelos modelos e capturado localmente. Não há WhatsApp.
O acesso pago termina em 24/12/2026 às 21h49 de Brasília ou ao atingir o limite
preventivo. Abrir a galeria e consultar a fila não consome inferências.
As versões anteriores e a instalação comercial foram preservadas.

## Variações adicionais sem API

Após c0bafe5, 5 dos 11 novos casos falharam antes do ajuste. Uma disjunção
ou lista com vírgulas podia escapar de uma negação. Duas exclusões diretas
viravam interesse. A ficha excluía a escova em um pedido de corte sem escova,
mas a consulta gerava uma visita dupla. A extração do assunto agora precede
a escolha entre consulta, preço e conversa.

No PostgreSQL, a consulta passou a oferecer só corte. A pergunta de preço
retomou os R$ 90 sem reservar. Em outra ficha, após pedido de retorno sobre
dois serviços, uma hesitação manteve os dois retornos. Uma recusa posterior
explícita encerrou apenas o da escova. Ficaram uma tarefa de corte e o
registro histórico da desistência. Nenhuma visita foi criada. Há 40 casos
no arquivo de regressão final, incluindo preço espontâneo e recibo de mudança.
