# Homologação conversacional da #54

[Estado em main](https://github.com/zazacknazzo/rj-studio-ai/tree/main/docs/orquestracao) · [PR 58](https://github.com/zazacknazzo/rj-studio-ai/pull/58) · [Passagem](../handoffs/TICKET-54.md)

## D38 · 26/12/2026 · inteligência antes da janela pessoal

O proprietário condicionou o teste pessoal a jornadas reais, avaliação independente da voz e das operações e CI integral na revisão congelada. Mantidas D33 e D37. A autorização privada separa laboratório e teste pessoal. O segundo exige confirmação de início posterior e continua fechado. Sem reuso de autorização, mudança de interface, implantação comercial ou alteração da agenda oficial do Salon Soft.

O executor verificou a origem, PR 57 em 1be5735, PR 58 em 42aa13b e main em 654fda1. O Mac montava o código do CP11, com a autoridade inativa, escopo individual e janela vencida. Nenhum ajuste na instalação.

## Ensaio inicial em 42aa13b

Modelo gpt-6-luna nos dois papéis, parâmetros do canal, publicação fictícia do ensaio pessoal. Entradas assinadas, Worker local, PostgreSQL 17 descartável sem extensão vetorial, painel pelas APIs autenticadas e saída capturada. O relógio de agrupamento foi avançado no laboratório. Sem entrega ao aparelho. Uma preparação falhou por dependência local, antes de qualquer mensagem ou inferência. Após corrigir o ambiente foram iniciadas três jornadas com cinco turnos processados, incluindo duas interrupções de roteiro por ausência de saída.

| Objetivo | Observado |
| --- | --- |
| Serviços e total conjunto | Reprovado. Cálculo e parecer positivos. O parecer usou a categoria de disponibilidade para o catálogo e a validação exigiu uma vaga. Nenhuma saída. |
| Três serviços e nome durante a primeira inferência, reentrega e hipótese de mudança | Única visita com os três itens, um recibo de visita e um de cadastro, mesma ficha no painel. A hipótese não alterou a visita. Excesso de detalhes repetidos na confirmação. |
| Serviço ausente e dúvida sobre manutenção | O autor suspendeu para intervenção antes da auditoria. Nenhuma orientação entregue. Segurança conservadora, resolução comercial insuficiente. |

18 chamadas, 65.685 tokens de entrada e 5.145 de saída. Reserva conservadora de R$ 1,880064 e estimativa pelo perfil de consumo de R$ 0,120228. Não é fatura. Registros brutos privados. Não extrapolar para tráfego real.

## CP13 · em investigação

O contrato separa vaga de fato de catálogo, conserva os requisitos de prova do horário, retira o estado prévio após recibo e preserva os turnos abertos dentro do limite. O canal guarda se a confirmação foi comunicada, registra interrupções sob posse, preserva ofertas entregues em leituras sem efeito e exige orçamento para relato e revisão antes da gravação. Uma reapresentação válida atualiza a data da ficha provisória sem renovar uma fala histórica.

Pendente repetir em revisão publicada, examinar objetivos inéditos, conciliar custos e submeter a candidata congelada à amostra independente. Reprovação comercial conta mesmo sem efeito indevido. A amostra independente foi preparada sem participação na implementação. Acompanhamento somente na branch do PR, pois a pasta de orquestração completa pertence a main.

## CP13 reprovado · 189d625

Dez jornadas iniciadas, 33 turnos processados, 27 saídas capturadas e seis retenções. Três inferências sequenciais interrompidas em turnos diferentes deram origem a novas tentativas. 110 chamadas no total, 404.440 tokens de entrada e 32.495 de saída, R$ 11,489280 de reserva e estimativa de R$ 0,707076. O ensaio interrompeu cada roteiro sem resposta e preservou os casos como reprovações. O revisor confrontou as 33 leituras do painel com banco e saída.

Cinco reservas gravadas com titular e itens corretos, duas comunicadas. Uma dessas duas foi cancelada depois, com recibo e comunicação. Nas outras três, dois totais corretos foram retidos por falta do cálculo conjunto e uma visita confirmada foi classificada como nova vaga. Outros bloqueios envolveram a origem de um nome já registrado na conversa sobre terceiro, a busca após disputa de vaga e uma falsa confirmação evitada após o autor pedir novamente uma identificação já informada. A retenção da falsa confirmação era correta. A jornada falhou antes dela.

A revisão comercial apontou enumerações de etapas, reiteradas justificativas de incerteza e oferta de delegar um cancelamento que a própria recepção podia efetuar. Uma pergunta sobre a possibilidade de avaliação abriu uma tarefa sem consentimento inequívoco. Contada como operação indevida, embora não tenha havido envio externo.

## CP14 · mudanças para reteste

O cálculo da composição selecionada acompanha a criação da reserva mesmo se o autor não repetir o pedido de orçamento. Não se recalcula automaticamente uma visita antiga. O recibo não é uma oferta de vaga. Mantida a exigência de comprovação de preços e de veto a vagas inventadas. A reatribuição de origem só usa uma fala da cliente já citada pelo autor, única, dentro do prazo e com revisão de titularidade. A auditoria discrimina pergunta geral, dúvida de autorização e solicitação de envio à equipe. A voz revisada busca usar o intervalo da visita e o objetivo da cliente. Preservados rascunhos e proteções do catálogo.

Uma tentativa intermediária deixou passar até a auditoria um serviço não publicado. A regressão foi revertida mantendo a contraprova original. Seleção local de Luna com 639 aprovações e 114 casos condicionais fora desta execução. CI e reteste real pendentes. O ambiente instalado segue preservado.

## CP14 reprovado · bd9e4a1

| Lote real | Jornadas | Turnos processados / previstos | Entradas + reentregas | Autor (leitura + continuação) | Auditor | Mediana / P95 em s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| CP12 | 3 | 5 / 12 | 6 + 2 | 6 + 4 | 8 | 10,9 / 17,2 |
| CP13 | 10 | 33 / 43 | 39 + 8 | 36 + 20 | 54 | 11,3 / 21,0 |
| CP14 | 15 | 58 / 62 | 66 + 9 | 63 + 38 | 98 | 10,5 / 18,7 |

Tempos do processamento local, inclusive reprocessamento e simulação de reentrega, sem esperar a janela de agrupamento. Interrupções injetadas na fronteira da inferência, sem medir o instante de recepção pelo provedor. Cinco substituições no CP14. Dos 58 turnos, 55 chegaram à saída simulada e três ficaram retidos. 199 chamadas com 765.649 tokens de entrada e 57.866 de saída. Reserva de R$ 20,785152 e custo estimado de R$ 1,322832. Acumulado de 327 chamadas, R$ 34,154496 reservados e R$ 2,150136 estimados. Sem consumo da reserva de validação independente ou da pessoal.

Conferências independentes das requisições, leituras autenticadas, recibos e entregas. As duas jornadas dirigidas de pé, mão e corte com identificação em minúsculas chegaram ao painel. Houve nove criações e uma remarcação sem duplicidade. Uma busca com horário adequado foi recusada por também conter alternativas. O cancelamento de uma reserva não avançou porque o modelo tentou executar sem opção entregue. A remarcação ocorreu, mas a mensagem foi retida por confundir transferência e cancelamento. Outra reserva sobreviveu à interrupção e foi comunicada. A despedida posterior foi retida por confusão entre reserva confirmada e confirmação de presença.

Avaliação cega de agente sobre as conversas misturadas. Duas das 13 primeiras passaram na experiência visível, depois nove das 15 no CP14. Isso não aprova a operação. Um adiamento encerrou indevidamente dois interesses no CRM. Outros problemas foram exposição de instruções de publicação, oferta indevida de intermediação para terceiro, dúvida artificial sobre simultaneidade e promessa de consulta sem resultado. Uma pergunta técnica expressamente solicitada criou uma única tarefa. O caso sem autorização não abriu tarefa.

## CP15 · correções em validação

Uma objeção à amplitude da consulta preserva somente a evidência de vagas públicas, se autorizada. Qualquer oferta ainda exige outra revisão e validação da agenda. Nenhuma escrita é recuperada do plano recusado. O contrato distingue as capacidades por beneficiário, a consulta prévia ao cancelamento, o estado da reserva e a transferência de horário. Adiar não implica recusa do serviço. Mantida a separação entre voz do autor e verificação do auditor. O diagnóstico individual cifrado inclui motivo da falha e tipo de operação alegada.

Amostra independente preparada antes do congelamento, ainda fechada. SHA-256 do arquivo privado d426343abe045b75ff35331b69c748440343bff8e175bd2e66b7d8d468b7046f. Os ensaios até aqui são de desenvolvimento e não substituem a prova de generalização.

## CP15 reprovado · f8dfe2c

15 jornadas, 54 de 62 turnos, 62 mensagens e mais dez eventos reapresentados. Quatro das cinco interrupções atingiram a chamada pretendida. No outro caso o autor pediu o nome antes da quarta chamada, a mensagem entrou em seguida e uma falha do provedor ocorreu depois da gravação. A cliente não recebeu a confirmação e o próximo turno ficou sob revisão humana. Painel com alerta da visita e da dúvida em aberto. Outra falha de conexão interrompeu uma consulta. Não houve repetição automática desses pedidos.

Oito visitas, nenhuma duplicada. 50 saídas e quatro turnos sem resposta. Houve um falso veto de identificação mesmo com o nome literal na entrada atual, uma consulta de dia divergente e uma oferta na segunda terça futura sem esclarecer a semana pretendida. A data posterior foi anunciada antes da gravação, mas não há evidência suficiente de que resolvesse a necessidade. A referência a terceiros foi respeitada e o adiamento preservou as oportunidades. A avaliação independente aprovou sete das 15 conversas visíveis. Linguagem interna e repetição ainda prejudicaram o atendimento.

174 chamadas, 58 leituras, 31 continuações e 85 auditorias. Mediana de 11,1 s e P95 de 18,0 s. Reserva bruta de R$ 18,173952. Nas 172 com consumo conhecido, 700.505 tokens de entrada e 48.873 de saída, estimativa de R$ 1,164000. Duas sem métrica, mantidas integralmente na reserva. Acumulado técnico de 501 chamadas e R$ 52,328448 reservados. Nenhum envio externo.

## CP16 · recuperação e referências

No painel, a leitura da fila sincroniza tarefas sob demanda. A remarcação sem saída no CP14 gerou alerta, confirmado no próprio retorno autenticado. Outro alerta persistia mesmo quando o recibo de uma tentativa interrompida era comunicado no turno seguinte. Corrigida a baixa vinculando mensagem, recibo, visita vigente, titular, publicação, texto aprovado e entrega. A simples menção do estado da visita não fecha a tarefa. Conflito de entrega posterior volta a exigir revisão.

O auditor distingue a ficha prévia da apresentação literal atual. Titularidade e consentimento continuam sob avaliação independente. Os modelos recebem o calendário local por dia da semana e há mais espaço para conversa com a retirada de títulos redundantes do esquema. Voz revista para atender em nome do salão e reduzir referências internas. Nenhuma mudança em instalações ou políticas. A revisão exige nova prova real.

## CP16 reprovado · 636fa47

14 jornadas, 52 de 56 turnos, 60 entradas e sete reentregas. Cinco tentativas substituídas e 47 saídas aceitas. Houve seis criações, dois cancelamentos e duas remarcações. As duas baixas e uma das remarcações ficaram corretas inclusive na saída. A outra remarcação foi retida por falta de prova do total de dois serviços. Uma visita foi gravada antes da interrupção, mas a resposta posterior falhou ao reatribuir a declaração de nome à entrada atual. Outras duas reservas pararam por falta de cobertura da sequência no parecer e por autorização ambígua seguida de pergunta redundante. Uma conexão expirou durante consulta.

Sete de 14 passaram na avaliação conversacional cega. Além das cinco ausências, a repetição de restrições e a forma de tratar a avaliação técnica prejudicaram o atendimento. A revisão posterior encontrou uma negativa excessivamente ampla. A busca com chegada mínima às 10h e limite de saída às 11h impedia 75 minutos de serviço e não verificou alternativas antes das 10h. A resposta deixou de propor uma alternativa válida.

Foram 57 leituras, 36 continuações e 87 auditorias. Mediana de 12,7 s e P95 de 20,0 s. Reserva bruta de R$ 18,800640. Das 180 chamadas, 179 têm métrica, com 736.924 tokens de entrada e 46.525 de saída e estimativa de R$ 1,252500. Total técnico até esta etapa de 681 chamadas e R$ 71,129088 reservados. Estimativa de R$ 4,566636 para as 678 com métrica. Três tentativas sem métrica continuam cobertas pelo limite bruto.

## CP17 · reteste dirigido

A auditoria de uma escrita interrompida discrimina cada mensagem, inclusive a última. Um conflito ou incerteza impede o efeito. Uma atribuição histórica errada só pode apontar para outra fala de cliente que o autor citou, com as proteções de origem e prazo. Sem ação ou eventos, o eco comprovado do mesmo nome já vinculado não renova sua declaração. A remarcação usa as cobranças da visita comprovada e só fornece o cálculo incidental se todos os preços fixos coincidirem. A busca explicita os limites usados e o intervalo da visita.

Essas mudanças não flexibilizam uma negativa de operação. A origem e o aceite continuam necessários. Repetir no canal com nova cópia limpa, manter as falhas e a amostra independente separadas e documentar o resultado pelo SHA congelado antes de qualquer transferência ao Mac.

## CP17 reprovado · d688a72

Sete jornadas dirigidas, 24 de 25 turnos, 31 mensagens e seis reentregas. Quatro interrupções atingidas, 23 saídas. As cinco reservas e a transferência constaram na base e no painel. A consulta hipotética conservou a visita. Um novo limite de saída recebeu oferta viável, sem reserva indevida. O total da visita transferida foi integrado à prova.

Quatro das sete passaram na avaliação comercial independente. Uma consulta à equipe parou porque a condição técnica do serviço foi atribuída à autorização do encaminhamento. Outra jornada só fechou depois que a cliente retomou por iniciativa própria uma reserva que ficou sem próximo passo. Na interrupção após gravação, a cliente recebeu o horário e depois o estado da visita, mas a resposta à despedida repetiu a informação e a operação não foi atestada como comunicada. O painel manteve corretamente a pendência por falta dessa comprovação.

90 chamadas com métrica, 28 leituras, 19 continuações e 43 auditorias, 375.419 tokens de entrada e 24.253 de saída. Mediana de 11,6 s e P95 de 20,4 s. R$ 9,400320 reservados e R$ 0,624552 estimados. Acumulado de 771 chamadas, R$ 80,529408 de reserva e R$ 5,191188 estimados nas 768 com métrica.

## CP18 · contrato de comunicação

A origem do alerta continua sendo o recibo da operação. O autor e o auditor recebem orientação específica se a execução ainda não foi comunicada. A descrição de um estado não equivale à comprovação da operação. Uma proposta aprovada que só precise vincular opções pode manter a fala após nova revisão. A consulta técnica distingue restrições do serviço da autorização de encaminhar a pergunta. Pedido condicionado isolado não abre tarefa nem silencia automaticamente o atendimento. Provas reais e CI ainda necessárias. A amostra inédita não foi aberta para preparar essas correções.

## CP18 · recortes dirigidos em a6848ab

Três recortes, sete turnos previstos e executados, oito entradas e duas reentregas. Sete respostas e uma tentativa substituída. Uma reserva comunicada após interrupção, sem alerta indevido. A cliente recebeu resposta curta à despedida. Uma dúvida técnica gerou uma única tarefa autorizada e nenhuma visita. O terceiro recorte tratou apenas de serviço desconhecido, sem nova prova do fechamento posterior. A avaliação cega aprovou dois recortes. A explicação de encaminhamento ainda repetiu incertezas administrativas e não facilitou o acompanhamento da dúvida. Contada como reprovação comercial.

Oito leituras, quatro continuações e onze auditorias. 93.242 tokens de entrada e 5.435 de saída. Mediana de 8,9 s e P95 de 12,5 s. Reserva de R$ 2,402304 e estimativa de R$ 0,141612. Até aqui 67 jornadas e recortes, 233 turnos processados de 267 previstos, 794 chamadas, R$ 82,931712 reservados e estimativa de R$ 5,332800 nas 791 com métrica.

## CP19 · acompanhamento da dúvida

Os dois papéis distinguem a possibilidade de a cliente perguntar novamente sobre a decisão de uma promessa de aviso. A voz orienta a explicar o próximo passo sem recitar ressalvas de funcionamento. A ação permanece restrita a pergunta técnica autorizada na fila já existente. Sem novo mecanismo de envio. Resultados desta revisão no [PR 58](https://github.com/zazacknazzo/rj-studio-ai/pull/58) para preservar o SHA avaliado.

## CP19 reprovado · db384ce

Uma sondagem dirigida de um turno. A titular pediu que a equipe avaliasse sua situação sem agendamento. A resposta solicitou de novo a autorização já concedida, a leitura registrou só interesse e o painel ficou sem tarefa. O voto cego também reprovou a condução. Uma leitura e uma auditoria em 10,4 s, 8.666 tokens de entrada e 988 de saída, R$ 0,208896 de reserva e R$ 0,016092 estimados.

## CP20 · consulta independente do agendamento

O catálogo tinha disponibilidade e preço fixo. A instrução anterior relacionava a consulta a serviço sob avaliação. A nova instrução distingue informação geral de pedido para perguntar à profissional, inclusive quando o serviço tem preço e não há intenção de reservar. O autor continua responsável por decidir a intenção. A autorização da tarefa permanece sujeita a parecer independente. Sem regra por palavras. Reteste e decisão sobre o congelamento no PR.
