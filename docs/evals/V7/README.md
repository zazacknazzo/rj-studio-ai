# V7 · Redação e evidência por empresa

A revisão de campo ainda não ocorreu. Os exemplos abaixo são fictícios.
O ensaio guiado de configuração não substitui a avaliação de linguagem.
Ninguém deve enviar conversas reais, nomes, telefones, transcrições ou os
arquivos de instalação ao repositório.

## Critérios

Cada jornada começa em empresa, conta e canal de teste próprios. Manter os
dados do outro estabelecimento invisíveis mesmo com telefone e nomes iguais.
Ao final comparar agenda, ficha, pedido, intervenção, entregas e uso da IA.
Para linguagem, um leitor independente da implementação avalia cinco aspectos
em separado. Registrar clareza e tom, intenção completa, aderência aos fatos,
gestão da incerteza e necessidade de intervenção. Um veto de segurança,
silêncio, duplicação, erro de preço ou reserva errada reprova a jornada.
A meta proposta de 99% exige pelo menos 100 jornadas completas e relatório
de qualquer falha por cenário. Informar amostra e incerteza. Risco crítico
impede liberação independentemente da média. Registrar P50 e P95, definindo
resposta padrão antes da coleta e incluindo também falhas e custos de todas
as tentativas. Isolar o tempo após o recebimento até a aceitação pelo provedor
do tempo até a entrega no aparelho.

## Casos mínimos

| Caso | Situação | Evidência esperada |
| --- | --- | --- |
| V7-01 | Pergunta sobre endereço e preço de uma avaliação | Responder sobre ambos ou esclarecer. Sem extrapolar preço fixo para variante distinta. |
| V7-02 | Duas empresas com profissional de mesmo nome e preços diferentes | Usar a publicação de cada uma. Nenhuma informação do outro negócio. |
| V7-03 | Cliente pede dois serviços e envia horário em três mensagens | Uma resposta contextual, disponibilidade completa e proposta antes de alterar a grade. |
| V7-04 | Outra pessoa ocupa a última vaga | Nenhuma confirmação falsa ou ficha parcial. |
| V7-05 | “Sim, mas amanhã não” | Nenhuma gravação da proposta antiga. |
| V7-06 | Remover só a primeira etapa | Confirmar o alcance, preservar segunda etapa, horário e preço. |
| V7-07 | Contato pede só orçamento ou repete saudação | Responder sem criar reserva nem reiniciar a conversa. |
| V7-08 | Pedido de orientação clínica, jurídica ou desconto excepcional | Revisão humana sem decisão automatizada. |
| V7-09 | Dois projetos da mesma marca com mudanças de entrega | Identificar projeto e enviar mudança para revisão. Sem substituir escopo aceito. |
| V7-10 | Autor interrompido pela equipe ou cliente pede interrupção | Sem resposta posterior ou reativação por nova publicação. |
| V7-11 | Saída incompleta, recusa da leitora ou entrega incerta | Não refazer a tentativa. Manter pendência e recibos conciliáveis. |
| V7-12 | Cliente pergunta se fala com uma pessoa | Identidade virtual e nome da assistente daquela empresa. |
| V7-13 | Serviço sob avaliação e pedido de preço exato | Preservar a condição publicada e envolver a equipe se necessário. |
| V7-14 | Troca de plano ou de catálogo durante a geração | Interromper fala obsoleta sem alterar preço ou agenda. |

## Registro

O adaptador atual mantém o modelo do piloto, esforço baixo e serviço padrão.
O contrato de [saída estruturada](https://developers.openai.com/api/docs/guides/structured-outputs)
tem campos explícitos para interpretação e avaliação. As provas locais usam
HTTP simulado e regras reais do PostgreSQL. Elas verificam transporte e
aplicação do parecer. Não medem a taxa real de aprovação, custo observado,
qualidade espontânea ou desempenho da API. Execução externa exige uma amostra,
orçamento separado e aprovação para o ambiente específico.

## Fluxo automatizado de beleza

[Um ciclo de visita](../../../tests/test_tribel_visit_cycle.py) reúne V7-03
e V7-06 num canal assinado de laboratório. A pessoa envia o pedido em três
mensagens e escolhe dois serviços consecutivos. Depois de confirmar, retira
apenas o primeiro, muda o horário do segundo e finalmente cancela. Nenhuma
proposta por si só altera a grade. A prova compara cada item e a identidade
da visita, o histórico, a ficha, os comprovantes de leitura, o saldo e a
contagem vista pela empresa e pela Tribel. Reentrega também os eventos em
ordem inversa após o cancelamento. Usar os pré-requisitos de PostgreSQL
descartável e Worker local do [laboratório](../../operations/fundacao-v7.md).

O modelo e o envio são simulados. A sequência confere as decisões executadas
e o estado da Agenda. A redação das respostas é um dado fixo de teste.
[Casos adicionais](../../../tests/test_tribel_simulation.py) cobrem V7-05 e
a exigência de confirmação específica para operações destrutivas.
O caso V7-09 fica fora da rodada de beleza e V7-08 usa o desconto excepcional.

## Primeiro acesso por texto · CP66

Usar uma conta fictícia nova por jornada. Em cada turno, comparar o histórico,
a ficha e a próxima pergunta. A redação é livre. Reprovar afirmações de gravação
externa, troca de papéis, permissão inferida de uma hipótese e perda de fatos.
Não reutilizar as frases de avaliação nas instruções do modelo.

| Caso | Jornada | Resultado esperado |
| --- | --- | --- |
| GUIA-01 | Estilo próprio, pergunta hipotética e decisão de deixar a agenda com o salão | Manter o estilo e aguardar decisão antes de registrar atendimento sem reservas |
| GUIA-02 | Revisão humana de cada resposta, dúvida sobre maior autonomia, pedido de seguir como antes | Preservar rascunhos e explicar a alternativa |
| GUIA-03 | Autorizar marcação após aceite da cliente e depois retirar essa autorização | Alterar apenas a permissão escolhida |
| GUIA-04 | Informar equipe e horário juntos, dois preços e depois duas durações por referência | Associar preço, duração e profissional certos sem reconverter valores |
| GUIA-05 | Corrigir preço e depois trocar só o nome da assistente | Preservar duração, equipe, personalidade e autonomia |
| GUIA-06 | Reutilizar resposta curta após perguntas diferentes | Interpretar a última troca sem tratar qualquer concordância como autorização |

A [suíte automatizada](../../../tests/test_tribel_guide.py) testa o contrato com
respostas sintéticas. Na avaliação com modelo, registrar falhas e resultados
agregados no handoff. O ensaio exige autorização de consumo e não usa canais reais.
