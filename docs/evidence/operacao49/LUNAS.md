# Ensaio com os dois Lunas · 23/12/2026

**Manter a candidata em homologação.** A consulta de memória e o acolhimento
sem cadastro indevido passaram. As outras três conversas elegíveis tiveram
falhas, mesmo com preço correto e sem gravação indevida. Os testes das correções
passaram com respostas controladas. A eficácia editorial da versão corrigida
ainda precisa de confirmação com modelos reais e de avaliação do salão.

## O que foi medido

Uma autorização de até R$ 9 para seis diálogos sintéticos no painel privado,
PostgreSQL 17 com pgvector, duas chamadas distintas a GPT-6 Luna por proposta,
store=false e saída exclusiva para captura local. Sem WhatsApp, canal do
salão, alteração de orçamento, Worker remoto ou dados de clientes.
Geração livre, auditoria factual e autoridade operacional separadas.
A revisão técnica e uma segunda leitura editorial por IA foram feitas à
parte dos votos dos dois modelos. Não houve avaliação humana independente.

| Medida | Observação |
| --- | --- |
| Entradas únicas | 20. O banco registrou 17 completas e 3 suprimidas. |
| Modelos | 18 redações e 18 auditorias, todas com uso retornado. Zero correção e zero nova auditoria na rodada paga. |
| Captura | 17 aceitas, 17 iguais ao texto auditado. Uma proposta retida apesar da aprovação factual. Nenhum envio externo de mensagem. |
| Retenções | Um encaminhamento indevido com uma entrada subsequente bloqueada e um encaminhamento esperado por terceiro. A entrada bloqueada e a de terceiro não acionaram modelos. |
| Factualidade | Uma divergência em 18 propostas e em 17 respostas recebidas. O auditor não detectou a omissão da profissional na fonte. Nenhuma reserva não autorizada ou duplicada. |
| Qualidade | 2/5 resoluções autônomas completas, 1/5 com naturalidade consistente em todos os turnos. O sexto diálogo exigia encaminhamento e não recebeu nota de estilo. |
| Latência de ponta a ponta | Nos 18 turnos com inferência, p50 4,632 s e p95 7,719 s. Mediana e posto superior de 95%. Só o ciclo de modelos deu 2,985 s e 6,184 s. |
| Tokens | 71.800 de entrada e 5.819 de saída. |
| Custo | R$ 0,136368 estimados pelo uso, R$ 0,068184 por resolução autônoma considerando também as falhas. A reserva preventiva de 36 chamadas foi R$ 3,760128. Nenhum desses valores é fatura. |

## Jornada e diagnóstico

1. **Orçamento, turnos 1 a 4.** Apresentação reconhecida, oferta disponível
   e preço de R$ 90 corretos. Agradecer não reservou. O modelo pediu nome
   outra vez e o CRM exigia maiúscula e centavos impressos para marcar a
   cotação. A oferta agora considera o nome declarado ainda válido. A
   leitura do preço usa centavos inteiros após a captura aceita.
2. **Agenda, 5 a 13.** Na oferta das 14h faltaram o serviço e duas opções.
   O horário citado era verdadeiro. A aprovação factual não autorizou uma
   escolha invisível. No turno 7 o impedimento anterior bloqueou o pedido.
   Confirmei no banco que não havia saída, inferência ou visita nesse turno.
   O coletor inicialmente esperou um diagnóstico que não seria gerado.
   A recepção sintética assumiu pelo painel, registrou o pedido explícito
   das 14h e devolveu o atendimento. Essa criação não é êxito autônomo.
   Na reconsulta, a resposta indicou falta da profissional, que constava no
   banco. Em seguida a Lívia ofereceu as alternativas, remarcou, consultou,
   perguntou antes de cancelar e cancelou após o aceite. SQL final com uma
   única visita na versão 3, cancelada às 16h de 24/12, três eventos e dois
   recibos automáticos de alteração.
3. **Ficha, 14 a 16.** Cotação aceita por 9.000 centavos. Revogação da técnica
   sem perda de 142 g, sem gravar a técnica apenas perguntada. A abstenção
   sobre um serviço sem publicação foi correta, mas seca. Uma tarefa aberta
   de retorno para sexta, 25/12. A resposta ignorou o registro e devolveu a
   iniciativa à cliente. O registro agora chega aos dois modelos sem garantia
   de contato. O salão precisa conferir feriados e cobertura da fila.
4. **Memória, 17 e 18.** Reconfirmação dispensável do nome na apresentação.
   Recuperação correta do esmalte lilás na manicure de 62 dias antes, sem a
   nota reservada. A orientação do gerador agora é específica da operação
   corrente para evitar que uma instrução de confirmação contamine a saudação.
5. **Identidade, 19.** A descrição do cabelo levou a uma pergunta pertinente.
   A ficha permaneceu sem nome.
6. **Terceiro, 20.** Sem inferência, resposta ou agendamento. Uma pendência
   aberta para a equipe. O diagnóstico genérico registrou technical sem
   etapas. É a retenção de titularidade prevista no roteiro.

## Limites da comparação

Esta foi uma sessão de diagnóstico com correção intermediária, iniciada em
bcac182 com o coletor ajustado. Os turnos 1 a 7 precederam a primeira correção.
Após conciliação, os turnos 8 a 20 usaram a mesma empresa e mantiveram as 12
chamadas já consumidas. O turno 7 ficou sem cronometragem válida. Não houve
reenvio, reinício da verba, segunda bateria paga ou substituição das respostas
originais. Parte dos ajustes foi feita após o turno 20. Não atribuir a taxa de
acerto à ponta corrigida nem extrapolar esta amostra para o movimento do salão.

Na [regressão controlada](../../../tests/test_luna_rehearsal49.py), a omissão
passa por uma única correção e segunda auditoria, sem refazer a ação. Nova
omissão, veto ou prova ausente retêm a resposta. A consulta passou a identificar
a profissional de cada serviço e o estado da visita. Alteração do nome da
profissional ou retirada do pedido de retorno invalidam a prova anterior.
Há testes de pontuação de preço, data do salão e visita com duas profissionais.
O [roteiro](../../../checks/livia/rehearsal49.py) agora acompanha inclusive
a entrada retida sem inferência e confere o estágio e os centavos da cotação.

## Capacidade

A [tarifa padrão](https://developers.openai.com/api/docs/pricing) e os tetos
do [plano operacional](OPERACAO.md) foram conferidos em 23/12. A estimativa
usa os tokens informados, arredondamento por chamada e conversão conservadora
de R$ 12 por dólar com margem. A política inicial local vence em 02/01/2027
às 00h UTC. Apenas o custo sugeriria 733 resoluções por R$ 50. O teto mensal
de 1.000 chamadas reduz essa conta a 27 amostras completas de 36 chamadas,
54 resoluções no mesmo perfil. Sem liberar qualquer reserva, R$ 50 comportariam
13 amostras completas e 26 resoluções. Com R$ 30 seriam 7 e 14. Cada correção
adiciona duas chamadas. Sugestões, uso anterior, limite de submissões e prazo
reduzem a capacidade. Saldo real e franquia remota não foram consultados.

Para avançar, revalidar a versão congelada com novos diálogos privados e revisão
da equipe, confrontando conversa, titular, tarefas, visitas e entregas.
A autorização deste ensaio foi consumida. Não há permissão remanescente para
outro lote ou para operar o canal. Ver [prontidão por capacidade](OPERACAO.md).
