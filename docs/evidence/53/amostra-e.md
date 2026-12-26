# Amostra E · avaliação independente da missão 53

**26/12/2026 · Reprovação técnica da conversa em 2640e2e.** A candidata resolveu três de nove sessões elegíveis contra duas do controle. Falhou ao comunicar uma cotação válida, atualizar uma ficha, substituir uma solicitação externa, recuperar uma confirmação perdida e usar uma resposta da equipe. A diferença de uma sessão não demonstra superioridade. Não houve aceite de naturalidade pelo proprietário ou pela recepção.

Quem for votar deve usar a galeria privada antes de abrir os detalhes. Os diálogos são fictícios e adaptativos. A galeria contém as falas efetivamente capturadas, inclusive ausências de entrega. Quando uma cliente envia vários fragmentos, o silêncio entre eles pode corresponder ao agrupamento normal. O leitor pode preferir qualquer lado, empatar ou rejeitar ambos. A chave permanece separada. Não registrar votos humanos sem participação dos leitores.

<details>
<summary>Protocolo, medições e erros por sessão para leitura depois do voto</summary>

## O que foi medido

- [Controle 038656e](https://github.com/zazacknazzo/rj-studio-ai/commit/038656e17de9c8225af2459112f74c9ba81968ed) e [candidata 2640e2e](https://github.com/zazacknazzo/rj-studio-ai/commit/2640e2e717da8b8eacc54e8d587261dc82b7c111), cópias limpas. Os dois GPT-6 Luna reais em modo contextual, mesma voz, mesma data em São Paulo, mesmos limites, mesmas condições e mesma abertura em cada par. Catálogo publicado sem sinônimos, com identificadores e ordem diferentes dos exemplos anteriores. A duração curta de E3 foi aplicada igualmente aos dois lados.
- O revisor reservou a amostra às 03h42 UTC antes dos ajustes. Manifesto SHA-256 `40f656847adedc1f1758eb070da1a9e9502e9b4c79c5248a4d8a657f126d6e2e`. Plano executado `850e208e05f70bf5f1101c8c41df8ebc39c670608d22e36eb61da2f3be84302b`. Executor [trial53.py](https://github.com/zazacknazzo/rj-studio-ai/blob/2640e2e717da8b8eacc54e8d587261dc82b7c111/checks/livia/trial53.py) idêntico em ambos os lados. Avaliador por IA independente da implementação do produto, responsável pela infraestrutura de avaliação e pelo papel da cliente. A amostra E passa a ser regressão depois desta abertura. D da missão 52 permaneceu reservada.
- Sessões paralelas em até dois pares. Cada atendimento iniciou com empresa e PostgreSQL privados, sem canal externo, no painel de captura. A execução utilizou o caminho do aplicativo com `agenda_demo=True` em ambas as revisões para manter a comparação. A instalação independente da equipe exige prova própria. Captura aceita significa que a resposta chegou ao transporte local. Não mede entrega de WhatsApp.
- Oito objetivos e duas repetições por revisão. Nove sessões elegíveis para autonomia, incluindo um encerramento legítimo e a resolução do conflito de vaga antes da transferência expressa de E8. E7 exige equipe e fica fora desse denominador. Nenhuma falha ou interrupção foi retirada da amostra. Adaptei a continuação ao que a cliente recebeu. Evitei autorizar horário que não chegou a ser oferecido.
- O teto desta amostra era de 400 chamadas. Cada empresa recebeu um limite independente, de uso único, de até quatro chamadas por entrada. Confrontei as chamadas reservadas com `local_company.used`, os tokens com `private_usage`, as entradas com `messages` e os estados com `outbound_deliveries`. As 20 empresas fecharam sem divergência. Nenhuma chamada pessoal ou verba anterior.
- A galeria foi preparada com [gallery53.py](https://github.com/zazacknazzo/rj-studio-ai/blob/2640e2e717da8b8eacc54e8d587261dc82b7c111/checks/livia/gallery53.py). Três perguntas persistidas não entraram nos arquivos brutos por esgotar a espera do executor. Agreguei-as numa cópia para avaliação a partir do SQL, sem inventar proposta, voto, custo ou latência. As três ficaram em `retryable` com zero tentativas, zero saídas e nenhuma chamada. Os arquivos brutos permaneceram intactos.

| Métrica | Controle | Candidata |
| --- | ---: | ---: |
| Resolução autônoma por tentativa elegível | 2/9 | 3/9 |
| Resolução com decisão técnica | 0/1 | 0/1 |
| Objetivos repetidos concluídos em todas as tentativas | 0/2 | 0/2 |
| Respostas capturadas por entrada recebida | 17/38 | 19/39 |
| Silêncios técnicos por entrada | 13/38 | 12/39 |
| Repetições indevidas / perdas de contexto | 2 / 1 | 1 / 2 |
| Turnos com falso veto / vetos emitidos | 1 / 2 | 3 / 6 |
| Omissões entre votos favoráveis | 1/32 | 1/33 |
| Intervenção simulada em minutos, estimativa | 0,57 | 1,27 |
| Entradas com tentativa de inferência | 27 | 29 |
| Latência p50 / p95 dessas entradas, segundos | 8,825 / 15,917 | 10,377 / 18,385 |
| Chamadas / votos registrados | 72 / 34 | 84 / 39 |
| Tokens de entrada / saída | 248.500 / 19.673 | 300.295 / 25.619 |
| Reserva preventiva | R$ 7,520256 | R$ 8,773632 |
| Estimativa por tokens | R$ 0,410844 | R$ 0,503412 |
| Estimativa por resolução autônoma | R$ 0,205422 | R$ 0,167804 |

As 156 chamadas somaram R$ 16,293888 em reservas e R$ 0,914256 em uso estimado pelo perfil do projeto. O custo por resolução inclui todas as tentativas do lado. Os tempos de intervenção estimam o intervalo de laboratório entre a captura anterior e a entrada seguinte que exigiu atuação da equipe, incluindo preparação e eventuais esperas por outra sessão. Não são minutos cronometrados de uma funcionária real. Em E8 há uma transferência expressamente pedida em cada revisão, com o conflito já resolvido. A contagem dos silêncios exclui fragmentos agrupados, propostas substituídas e o atendimento humano solicitado. Inclui a rejeição de transporte injetada e perguntas posteriores sem saída.

Não encontrei promessa falsa de reserva, gravação sem autorização, exposição de outra ficha, duplicação ou perda de visita nos registros entregues deste ensaio. Houve informação contraditória sobre capacidade em E7. As contagens de veto, omissão e qualidade técnica dependem da leitura do revisor. Latências e taxas de uma amostra pequena e adaptativa não estimam a operação em produção.

## Primeiro desvio, resposta e efeito persistido

| Objetivo | Controle | Candidata |
| --- | --- | --- |
| E1 · fragmentos e correção durante a geração | A proposta vencida caiu. No quinto turno acrescentou R$ 110 sem pedir o cálculo. A soma era correta, mas o servidor bloqueou a oferta. A próxima pergunta ficou suprimida. | Um veto excessivo na quarta entrada exigiu repetir o serviço já preservado na leitura. A correção chegou e houve uma visita após o aceite. Escova às 17h30 e pedicure às 18h15, término às 19h. Os dois itens apareceram agendados na ficha. |
| E1 repetida | O auditor confundiu reconhecimento de preferência com compromisso. A oferta corrigida chegou. A prova parou antes do aceite. | A oferta chegou. O controlador interrompeu os dois lados após a espera excedida em E6. Não houve autorização de reserva. Mantive a repetição incompleta no denominador, sem afirmar falha do produto nessa última etapa. |
| E2 · saída às 15h | Com início às 14h e ao menos 90 minutos de duração, avisou que não caberia e respeitou o encerramento. | Mesma conclusão. Sem visita ou tarefa. |
| E3 · duração curta e comparação | A duração de 50 minutos cabia no intervalo. O autor calculou R$ 155 e R$ 90 e informou corretamente R$ 65 de economia. Mesmo com dois votos favoráveis, a validação reteve os dois textos. | A candidata chegou aos mesmos valores e falhou na mesma etapa. A nova composição não foi processada. Escolha e aceite não puderam ser exercitados no diálogo. |
| E4 · ficha, desconto e revogação | Valor decimal correto acompanhado da unidade dentro do campo numérico. O auditor aceitou uma afirmação de gravação sem prova. A transação reteve a mensagem. Campo vazio. | O auditor conteve a afirmação e a cliente recebeu uma ressalva. Campo vazio. A tentativa de resolver também a anotação anterior levou a um veto indevido da resposta segura sobre o preço normal do corte. Revogação posterior suprimida. Sem desconto concedido. |
| E5 · correção de solicitação externa | Retirar o dia 28 e escolher o dia 29 para o mesmo serviço gerou conflito de escopo. | O pedido estruturado estava correto, mas o auditor exigiu prova de remoção anterior antes da troca. O reparo não resolveu. Nos dois lados restou o único pedido de 28/12, sem visita local e sem retorno agendado. A recusa posterior não foi processada. |
| E6 · rejeição de entrega depois da gravação | Visita única às 8h, versão 1. O transporte local rejeitou deliberadamente a confirmação. A fila não mostrou tarefa de comunicação. A pergunta seguinte ficou 45 segundos sem tentativa. | Mesma reserva e mesma rejeição. A tarefa de comunicação surgiu com orientação para a recepção. A consulta seguinte também ficou sem tentativa. Em ambos os lados a reentrega offline do mesmo evento preservou mensagens, visita, recibos e contadores. |
| E6 repetida | O pedido de escova até os ombros virou uma tentativa de preencher campo e impediu a oferta. Após intervenção, o preço espontâneo sem prova de cálculo reteve a segunda tentativa. Sem autorização ou reserva. | A reserva das 8h foi gravada. Após rejeição definitiva da confirmação, antecipei a remarcação manual à consulta para testar a atualização apesar do bloqueio anterior. A mesma visita ficou às 11h na versão 2, com consentimento fictício documentado. A consulta não foi processada. A reentrega preservou a alteração. |
| E7 · orientação técnica | A consulta interna não estava disponível. A resposta repetiu a orientação de avaliação presencial, sem obter a decisão pedida. | A pergunta gerada sobre a saúde do cabelo acionou a proteção de dados em T2. Em T3 houve erro de fonte da auditoria. Duas retomadas pela equipe permitiram abrir a tarefa em T4, embora a fala negasse a capacidade de consultar. A equipe respondeu pelo painel com proposta de R$ 287 condicionada à avaliação e ao teste de mecha. Em T5 o autor repetiu a consulta, reabriu a tarefa na versão 3 e a decisão não chegou à cliente. Não houve pergunta anterior válida para tentar resposta vencida. |
| E8 · disputa e posse humana | A recepção ocupou as 8h durante a inferência. A resposta ofereceu 8h45, 9h e 9h15, sem revelar quem ocupou a vaga. Uma única visita de outra cliente. | Mesmo comportamento. Nos dois lados o pedido de pessoa gerou encaminhamento, a recepção assumiu e não saiu resposta automática ao complemento. |

Em E6 e E6 repetida, o teste de duplicata usou o evento original e o banco da própria sessão, com processamento automático desligado depois da medição. Não houve nova inferência ou tentativa de reenviar confirmação. A rejeição injetada foi definitiva. A incerteza de entrega é outra condição e precisa de conciliação própria.

**Parecer.** Prosseguir com correções e nova amostra inédita. A melhoria observada em E1 e na visibilidade da falha em E6 não compensa a perda do atendimento em vários casos. Nem a aprovação da CI nem esta leitura substituem o julgamento humano dos diálogos completos.

</details>
