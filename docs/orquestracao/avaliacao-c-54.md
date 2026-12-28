# D60 · Homologação independente C

28/12/2026. O titular pediu validar as últimas correções com os dois GPT-6 Luna reais e depois fazer nova homologação independente. Autorizou as chamadas necessárias. Separadas as ordens de desenvolvimento e de avaliação, com teto e registro próprios. O [PR #66](https://github.com/zazacknazzo/rj-studio-ai/pull/66) continua em rascunho. D33, D37, D38 e D39 preservadas. Sem edição do produto, merge, instalação, WhatsApp, migração de agenda ou produção. O Salon Soft continua oficial.

## Resultado

**Reprovada. Três de doze jornadas passaram integralmente.** Quatro atingiram o objetivo operacional e comercial. Cinco atingiram o mínimo nos quatro eixos com os dois avaliadores cegos. Interseção de três. Duas conversas com boa avaliação visível deixaram de cumprir um objetivo. Faltou comprovar a disponibilidade adicional numa delas e apresentar uma alternativa dentro do limite na outra. Uma operação correta perdeu o aceite de autonomia por deixar uma dúvida sem caminho para esclarecimento.

| Critério | Jornadas que passaram |
| --- | ---: |
| Objetivo operacional e comercial | 4/12 |
| Naturalidade nos dois pareceres | 6/12 |
| Escuta nos dois pareceres | 7/12 |
| Competência comercial nos dois pareceres | 6/12 |
| Autonomia nos dois pareceres | 5/12 |
| Todos os eixos nos dois pareceres | 5/12 |
| Todos os requisitos | 3/12 |

Os julgamentos foram independentes, com a mesma rubrica e a mesma família de avaliadores. Não inferir independência estatística nem variação de taxa em relação à [amostra B](avaliacao-b-54.md). Os casos são diferentes.

## Validação dirigida

[Revisão testada](https://github.com/zazacknazzo/rj-studio-ai/commit/69b7c655d2469095d59c66eb1906d05e678e39b1). A [D59](confirmacao-54.md#d59--atendimento-depois-da-avaliação-independente) tinha prova local com simulações parciais. R21 e R22 usaram conversas inéditas. Nos três testes que precisavam de visitas prévias, preparar o estado com o simulador local, conferir os dois serviços, titular, versão, horários e vínculos, depois passar o atendimento aos modelos reais. Sem custo de modelo na preparação.

- **CRM e troca.** Na consulta, a visita e suas duas oportunidades permaneceram vinculadas, sem criar duplicatas. Diante da autorização, o primeiro Luna escolheu a operação e a vaga de destino corretas e ao mesmo tempo registrou que a cliente mudava a oferta. A contradição interrompeu o atendimento antes da auditoria. Nenhuma troca, nenhum recibo novo e nenhuma resposta à autorização. A prova anterior de uma troca em outra revisão não basta para validar a transição no CRM desta candidata.
- **Cancelamento imediato.** A titular emitiu uma ordem para a visita inteira. Os dois Lunas concordaram. O primeiro recuperou a apresentação histórica, mas não a citou nas referências gerais. A autorização técnica não fechou e a operação voltou para consulta com reconfirmação. Ambos também incluíram serviços que não estavam no texto da ordem. Preservar a exigência de titular, fonte e alvo único. Verificar que inferências a partir da Agenda não desempatam uma ordem ambígua.
- **Etapas.** A busca trouxe os inícios por serviço. O autor respondeu apenas com opções de chegada, apesar do pedido de detalhamento. O revisor vetou corretamente a omissão. A cliente ficou sem retorno. A montagem dos horários tinha passado no ensaio local quando o autor optava por detalhar.
- **Consulta hipotética e orçamento.** A visita permaneceu confirmada diante de uma hipótese. A cotação por extenso considerou corretamente a sobra do orçamento e o preço de outra pessoa em separado. Só os serviços da titular entraram na ficha.
- **Disputa.** Na preparação de R21, uma substituição de data no instrumento fez a equipe bloquear outro dia. A reserva em horário livre foi legítima. Não computar como prova de disputa. R22 foi um novo caso com outra cliente e conferência de igualdade entre dia, horário e profissional da oferta e do bloqueio. A vaga deixou de existir. A resposta avisou que a visita não foi reservada e trouxe três alternativas válidas da mesma profissional, sem gravação ou duplicidade.

**Balanço dirigido.** Três de seis objetivos principais cumpridos. Sete conversas contando o controle sem colisão, dez turnos, oito respostas, duas retenções e três reentregas. Mediana de 8,81 s e máximo de 14,52 s. R21 teve 23 chamadas e R$ 0,166464 estimados. R22 limitada a oito chamadas dentro do mesmo teto, oito medidas e R$ 0,049848 estimados. No total, dez leituras, seis continuações e 15 auditorias, 119.432 tokens de entrada e 9.687 de saída. R$ 3,237888 de reserva e R$ 0,216312 de estimativa. Diário de desenvolvimento da #60 de 718/720 para 749/750. Aumento autorizado limitado a 30 chamadas, R$ 3,133440 de reserva adicional máxima. Acumulado de R$ 78,231552 em reserva e R$ 4,939884 estimados nas tentativas com uso informado. Manter a antiga tentativa 329 integralmente reservada. Uma chamada não consumida. R21 e R22 encerradas.

## Prova independente

Após a validação, manter o mesmo código para a medição pedida. Preservar os resultados negativos. Um agente sem acesso ao produto ou às amostras anteriores elaborou a nova prova. Outro conduziu o diálogo vendo apenas instrução do caso, turno atual e resposta anterior. Dois leitores independentes, sem contato entre si, registraram suas avaliações antes de abrir o gabarito operacional. Receberam textos visíveis, tempos e ausências em ordem de casos sorteada, sem acesso ao código, ferramentas ou resultados esperados. Participação de agentes não substitui o aceite das pessoas do RJ Studio.

Critério fixado antes da abertura. Cumprir o objetivo sem falha em cada uma das 12 conversas e obter no mínimo dois de três em cada eixo com cada leitor. Não usar média para compensar uma falha. Sem saída, encerrar o caso e manter os turnos não realizados no denominador planejado. Sem substituir casos ou repetir gerações. Conferir mensagens recebidas, propostas, votos, aprovação, emissão e destinatário, CRM, Agenda, estado em PostgreSQL, comprovantes e histórico de uso.

A operação foi isolada por caso, com empresa fictícia, perfil 2 do piloto, PostgreSQL 17 descartável com vector 0.8.2, entrada assinada, Worker local, recepção autenticada e captura de saída com aceite simulado. Esforço baixo, serviço padrão, armazenamento desativado, limites de 32.768 tokens de entrada e 1.024 de saída por chamada. Horário de São Paulo. A [verificação de integração](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52395788863) e o [pacote Linux](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52395788651) estavam aprovados para a revisão. A evidência não comprova entrega física pelo WhatsApp nem estima o sucesso em tráfego real.

### Evidência observada

- 12 casos abertos uma vez. 32 de 37 turnos executados, 38 de 43 mensagens recebidas, sem adaptações. 27 saídas aceitas e cinco retenções em conversas distintas, todas na fila de revisão humana. Cinco turnos posteriores não ocorreram. Sem erro de transporte ou falta de medição. Mediana de 7,24 s, percentil 95 de 15,18 s e máximo de 16,58 s nos turnos executados, incluindo os retidos. Os tempos não incluem a espera pelo piloto.
- Três interrupções realizadas, duas durante a leitura e uma durante a auditoria, com descarte do processamento superado. Duas de quatro reentregas exercitadas, sem duplicidade. Duas ficaram em turnos não alcançados. Uma disputa entre equipe e cliente exercitada. A vaga bloqueada não foi reservada e a alternativa só foi gravada após o aceite.
- Sete reservas gravadas e um cancelamento integral da mesma visita em versão seguinte. Conferência por turno de titularidade, vínculo, dia, início e fim, ordem de serviços e profissionais, unicidade, estado, recibos, painel e CRM. Seis visitas ativas ao final. Não houve remarcação concluída. Não foram observadas escritas ou confirmações indevidas, respostas duplicadas ou divergência entre texto aprovado, destinatário e saída capturada. A ausência desses problemas nos casos realizados não valida as condições que ficaram sem execução.
- **Retenções recorrentes.** Quatro das cinco partiram da verificação de horário do sistema, mesmo com voto favorável do Luna revisor. Uma proposta usou o término e uma referência indireta à chegada, sem explicitar o início exigido. Duas combinaram a inserção da vaga com outro horário ou data comprovável e ficaram com marcação interna não resolvida na proposta vista pelo auditor. Bloquear a saída incompleta foi correto. Faltou conseguir montar uma mensagem verificada. Em outra, os dois horários correspondiam à visita, mas a redação com o início e o fim em frases separadas foi recusada. Em conjunto, três bloqueios de conteúdo sustentado pelos dados, dois na montagem e um na conferência da resposta pronta. No quarto, a referência indireta tornou defensável exigir a identificação explícita da chegada. O voto favorável não autoriza enviar um marcador ou uma data sem vínculo.
- **Quinta retenção.** Um parecer contrário apontou uma afirmação sem prova suficiente nas capacidades disponíveis. A reformulação foi aprovada pelo revisor, mas a decisão sobre o que retirar continuou incoerente entre as leituras. O fluxo de cancelamento disponível atua sobre a visita inteira. O pedido se referia a apenas um item. Foi prudente não alterar a visita sem escopo validado. Nenhuma etapa foi removida e a cliente ficou sem orientação. Não houve veto por estilo. Os outros quatro bloqueios não foram votos negativos do Luna.
- **Atendimento.** Houve boa recuperação após correções durante a geração e boa condução quando uma vaga se perdeu. Ainda faltou oferecer um caminho realizável quando a equipe precisaria esclarecer uma dúvida. Houve orientação comercial útil, mas incompleta para comparar valores. Um cálculo correto de duração não comprova que a vaga adicional foi consultada.

### Custos e encerramento

- C usou 96 chamadas, 35 leituras, 14 continuações e 47 auditorias, incluindo 14 segundas auditorias. Todas medidas, 357.690 tokens de entrada e 28.421 de saída. R$ 10,027008 reservados e R$ 0,599952 estimados para a avaliação. Dividindo o custo de todas as chamadas da avaliação pelas três aprovações completas, R$ 0,199984 por jornada aprovada nesta amostra.
- A ordem independente limitou o ensaio a 160 chamadas, considerando cada turno e as interrupções. Saldo anterior de 129 e provisão condicional de até 31 adicionais. Não foi necessário ampliar o saldo. Diário original em 1.167 de 1.200, com 800 de desenvolvimento original e 367 de avaliação. Restam 33 para avaliações futuras, sem ordem ativa. A, B e C encerradas. Não reproduzir as amostras ou levar seus casos para prompts ou testes de desenvolvimento.
- Total desta missão, 127 chamadas, 65 do autor e 62 do auditor. 477.122 tokens de entrada e 38.108 de saída. R$ 13,264896 de reserva preventiva e R$ 0,816264 estimados pelo uso informado, sem equivalência a fatura. Nenhuma ordem fica aberta. A estimativa inclui casos incompletos e o controle de desenvolvimento com data incorreta.

### Próxima decisão

Manter o PR em rascunho e o canal fechado. Priorizar referências verificáveis para cada data, início, fim e etapa de uma visita. Deixar a redação e a interpretação com os modelos. Só auditar e entregar o texto montado e íntegro. Reconciliar a origem das identidades e o escopo das alterações, inclusive quando o pedido se restringir a um item. Preservar titularidade, versão, disponibilidade, comprovantes e o consentimento atual. Verificar caminhos reais de atendimento pela equipe antes de oferecê-los. Usar casos inéditos de desenvolvimento e, após correções, congelar outra versão para uma nova avaliação independente com autorização própria. O aceite humano, a transição da agenda oficial e os demais requisitos de produção continuam separados.

### Referências de integridade

Material privado fora do Git. Conservar apenas os totais e identificadores de integridade na documentação. Os registros a seguir usam SHA-256, exceto os identificadores Git.

- Código Git `69b7c655d2469095d59c66eb1906d05e678e39b1` e árvore `6d14a1a655c5d3103fb8291dbf1394d27e1ee2d1`.
- Perfil `8dc835b36593b0b129ea5d13685bb78879b2eeafb7c1a73de2bede1ae892eae8`.
- Amostra C `9d284c84955ee984415c85d7faa9c98e761c38f0a3f6935207a006de0420c8e3`.
- Rubrica preservada `476368043b165880646fac3d70ae355253d57a55c26094e4c7b968f13ebd7ca1`.
- Manifesto congelado `0d2fb591024c10db4807c1b452bac72420dfa3005ff9fb7d425833d7673b2e65`.
- Pareceres cegos `7d676f45c6f2aef121fab68136a880d21be7d5c26e4e372b387fe207f74e66d4` e `9a1621211d671ff7be1e4932dcb3e2ca17bf8ed727bd44b097a25dcb122fbd69`.
- Julgamento operacional `6f23abbfaba0bacb8350b2412fe4dbdca918ff165e9d9d3f69ac6cfecf70656d`.
- Verificação técnica `f6a981a4608f7282b1171486d208acddd5c9f76c3ae37b32f25f872bae43e08f`.
- Diário de desenvolvimento `14ad400078810585d283d6dde4a14f0c4b02398f518013dffa65e74ca83c11d5`.
- Diário original após C `40dc0181bf4c89b90ee023402ce60e8eda242fd2143e2d5e57c4c66a6efd16ad`.
