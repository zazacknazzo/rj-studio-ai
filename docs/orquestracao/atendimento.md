# Como avaliar a Lívia em uma conversa

## Atendimento no painel

D48. A conversa pessoal exibe quem responde, com o controle fixo junto do histórico. Se a Lívia já atende, é possível assumir. O operador que assumiu pode devolver a conversa mediante confirmação, após resolver uma eventual pendência. Isso vale a partir da próxima mensagem. Uma transferência não gera mensagem ou repetição automática. Sessão inativa não pode ser reaberta por esse controle. A verificação da autoria da pausa é independente da permissão para escrever manualmente.

Agendamento detalha etapas, duração, valores e situação. Na ficha, próxima visita ganha prioridade, a equipe aparece uma vez por profissional e o resumo deixa de tratar a mesma reserva como várias oportunidades abertas. A aba Oportunidades preserva as linhas individuais. Nenhuma mudança em regras de reserva, CRM ou conteúdo do diálogo.

## Parecer da R05

Revisão editorial do orquestrador, dez jornadas novas, sem comparação controlada. Na fala entregue, nenhuma nova saudação dentro da conversa, dois emojis em diálogos diferentes, nenhum término espontâneo. Quando perguntado, informou corretamente o fim. A cliente que mencionou dois serviços recebeu uma pergunta sobre o dia, sem preço automático. A oferta agrupou os três inícios corretos, ainda com expressão burocrática. Houve seis convites idênticos para reservar em diálogos distintos, nome completo numa confirmação e um encerramento redundante. Não impor contagem, sinônimos artificiais ou respostas prontas.

Na venda, aproveitou o dia já informado e o teto de gastos, respeitou a pausa e a retirada de autorização durante o processamento. Recuperou um conflito de agenda com três vagas válidas, embora pudesse explicar melhor que a disponibilidade mudou. A cotação simples ficou passiva e a proposta adaptada a uma objeção nem chegou à cliente. Avaliação editorial subjetiva de 0 a 10, considerando somente o que chegou à cliente e os silêncios. Naturalidade 7 (45%), iniciativa 6 (40%), continuidade 7 (15%). Resultado 6,6. A leitura dos registros operacionais é separada. Ainda não há base para liberação geral.

## Voz e decisão comercial

D47. Mediação do orquestrador em 27/12 no PR #62. Menos instruções técnicas, ativadas segundo o contexto. O autor revê a própria fala onde há histórico, mantém a voz de uma recepcionista experiente e conduz a escolha sem orçamento automático ou pressão. Dois diálogos mais longos ilustram ritmo e continuidade. Na leitura, a decisão estruturada vem antes do texto, sem nova chamada ou veto linguístico. A saída só entra quando pedida. Mesma auditoria factual e de autorização. Redução de 49% nos caracteres de instrução de uma leitura simples, sem inferir redução equivalente de custo.

Sétimo ponto em laboratório com dez diálogos inéditos, incluindo interrupção, desistência, objeção, conflito, orçamento e cancelamento. Avaliar turnos em sequência, oportunidade comercial, contexto, latência, falsos bloqueios e correspondência entre fala, CRM, Agenda e comprovantes. Não é avaliação independente.

[Início](README.md) · [Decisões D11–D14, D28–D29, D33 e D39](decisoes.md) · [Serviços e Agenda](produto-v2.md) · [Canal](operacao.md)

**O teste de qualidade é o diálogo que a cliente recebe, incluindo o próximo turno.** A pessoa precisa sentir que foi ouvida, obter uma resposta útil e conseguir avançar quando quiser. Uma resposta factual pode ser comercialmente ruim.

## Voz do RJ Studio

### Continuidade após a D46

Na nova persona o titular apontou repetição da saudação e do emoji em duas respostas seguidas. Entrega verificada nos dois turnos. A reconstrução em modo de leitura, usando a publicação e o histórico elegível, recuperou as duas falas anteriores ao segundo pedido, sem corte ou mudança de pessoa. A primeira resposta já havia sido aceita antes da segunda entrada. A política de privacidade não conserva o pedido completo ao modelo. A reconstrução não prova a entrada exata que ele recebeu.

O [autor](https://github.com/zazacknazzo/rj-studio-ai/blob/f98a12ae60f736293e3bd9e130fb3d08ee6a7667/src/rj_studio_ai/livia_pg/dialogue.py) já recebe orientação de continuidade. O [perfil](https://github.com/zazacknazzo/rj-studio-ai/blob/f98a12ae60f736293e3bd9e130fb3d08ee6a7667/src/rj_studio_ai/livia_pg/owner_workspace.py) já pede poucos emojis. Em uma simulação local de pedido simples com o perfil de ensaio, o primeiro envio continha 11.343 caracteres de instruções, dos quais 808 em RECEPTION. O tamanho é um dado de projeto, sem prova de causalidade.

**Proposta em avaliação.** Consolidar a voz, tirar redundâncias e expor instruções técnicas conforme as capacidades efetivamente disponíveis. Mostrar conversas inteiras com transições, diferenças de ritmo e encerramento. Preservar o histórico autorizado e avaliar se a resposta acrescenta algo útil antes de avançar. Comparar com a base em diálogos inéditos, incluindo custo, demora, insistência, retenção da escolha, operação e entrega. Sem veto de estilo pelo auditor, fórmulas de linguagem ou inferência adicional por padrão. A falha de interrupção de D43 exige reprodução técnica própria. Sem ordem de implementação ou rodada paga nesta análise.

### Saída só a pedido

**D46 · 27/12/2026.** Substitui a discricionariedade da D44 sobre a previsão de saída. A orientação de agrupar os horários não bastou. A estratégia de ensaio ainda recomendava destacar chegada e saída e a continuação sugeria anunciar o término conforme a rotina da cliente. O titular definiu que a hora de saída só deve aparecer se a cliente perguntar pelo término. Para oferecer vagas, dizer o dia e as opções de início em linguagem de WhatsApp, inclusive quando há vários serviços. Considerar os compromissos ao selecionar opções, sem recitar a sequência ou os finais. Manter o dado no contexto para conferir a viabilidade e responder a uma pergunta explícita. Aplicar também em confirmações e remarcações. A orientação pertence ao autor. Sem filtro lexical, alteração de horário, resposta fixa ou veto editorial do auditor.

### Oferta de horários

**D44 · 27/12/2026.** A leitura do titular é que a oferta soou como um relatório, com repetição de chegada, saída e sequência de serviços. O ponto central é a maneira de apresentar os horários. O [prompt do autor](https://github.com/zazacknazzo/rj-studio-ai/blob/518e69695efe8c1dbc4e7ecbbfe530e0360d97f7/src/rj_studio_ai/livia_pg/dialogue.py) orienta a dizer o dia ou período uma vez e juntar as horas numa frase quando fizer sentido. Pode mostrar várias vagas próximas. Preservar cada horário individual e evitar dar a entender que o intervalo inteiro está livre. Quando houver um compromisso, a previsão de saída da própria opção ajuda a escolher. Respeitar o período solicitado e os limites da amostra. Sem seleção determinística ou modelo adicional.

**Provas.** O primeiro rascunho ocupou espaço demais em três casos de histórico longo. A orientação compartilhada ficou curta e os detalhes acompanham o resultado da consulta. Os casos voltaram a passar sem mudar os limites. A seleção local teve 936 aprovações e 331 exclusões. As respostas simuladas com uma, duas ou três vagas verificam o vínculo das ofertas mencionadas. A fala espontânea ainda requer observação em nova execução autorizada. Ver [handoff](https://github.com/zazacknazzo/rj-studio-ai/blob/518e69695efe8c1dbc4e7ecbbfe530e0360d97f7/docs/handoffs/TICKET-54.md). A interrupção do aceite em D43 continua separada.

### Naturalidade e iniciativa comercial

**D42 · direção do titular em 27/12/2026.** A prioridade é a qualidade da conversa e da condução comercial. O titular aprovou a implementação em D43.

**Diagnóstico editorial do orquestrador.** Na [revisão da sessão](https://github.com/zazacknazzo/rj-studio-ai/blob/02d9314782bcce92c1b999921b8624ff317f0f0e/src/rj_studio_ai/livia_pg/owner_workspace.py#L86-L141), os cinco exemplos do perfil de ensaio cobrem descoberta, objeção, acompanhante, prazo e pausa. Nenhum acompanha uma decisão até a confirmação. A [orientação de recepção](https://github.com/zazacknazzo/rj-studio-ai/blob/02d9314782bcce92c1b999921b8624ff317f0f0e/src/rj_studio_ai/livia_pg/dialogue.py#L181-L189) já pede iniciativa e continuidade. Na jornada observada, a cotação reuniu horários muito próximos, detalhes da execução e pedido de identificação. A identificação voltou a ser solicitada na resposta seguinte. A remarcação confirmou o efeito, mas repetiu o itinerário.

**D43 · [PR #62](https://github.com/zazacknazzo/rj-studio-ai/pull/62).** O primeiro Luna ganha liberdade para adaptar o tom e perceber quando descobrir, sugerir, facilitar a escolha ou encerrar. Usar o que mudou na conversa para decidir o que dizer. Acolher um receio, considerar o prazo ou salvar uma visita por troca de dia quando fizer sentido. Dar espaço à indecisão e ao cancelamento. Consultar horários dispensa identificação. Para reservar continua valendo a regra do nome completo.

A [oficina com 16 conversas fictícias](https://github.com/zazacknazzo/rj-studio-ai/blob/417f0be31f47bd638601d521d3e8ed301662febe/docs/evals/V2/recepcao-d42.md) inclui a mesma resposta curta com intenções diferentes. Quatro diálogos de dois turnos ficam no [perfil do ensaio](https://github.com/zazacknazzo/rj-studio-ai/blob/417f0be31f47bd638601d521d3e8ed301662febe/src/rj_studio_ai/livia_pg/owner_workspace.py). O primeiro Luna os recebe na leitura e na continuação. Os exemplos são inspiração e não autorizam nada. Sem busca por frase, inferência adicional ou nota do auditor. Proposta de avaliação cega com naturalidade 45%, iniciativa comercial 40% e continuidade 15%. Conferir fatos e efeitos separadamente. Ainda sem evidência de melhora espontânea.

### Referência do titular após a reserva e a remarcação

**D41 · 27/12/2026 · avaliação do titular.** O titular reconheceu na [jornada pessoal da D40](confirmacao-54.md#d40-e-revisão-independente) o fluxo que quer preservar para o MVP. Considerou a conversa razoavelmente boa e priorizou refinar a forma de atender. É uma preferência de produto sobre a experiência testada. Permanecem os critérios de segurança, homologação e liberação de D33 e D37–D40. Nenhuma autorização adicional de operação ou lançamento.

Na avaliação, observar se a Lívia preserva a escolha quando o nome chega depois, troca a data mantendo a composição e confirma com clareza o que ficou valendo. Na conversa de teste, a última mensagem tratou o término como certo. Quando for uma previsão, preservar essa nuance. Evitar repetir a composição inteira a cada turno quando a cliente já sabe o que escolheu. A orientação é de qualidade, sem texto obrigatório nem veto por estilo.

A Lívia escreve em português brasileiro como uma recepcionista experiente de salão. Responde ao que a cliente pediu, aproveita o que ela já disse, mostra iniciativa e sabe quando parar. Ajusta a informalidade, o tamanho e o ritmo ao contexto. Normalmente não usa emoji. Um ocasional é suficiente. Evitar apresentação espontânea, entusiasmo artificial, repetição da pergunta e listas prematuras. Se questionada sobre a identidade, responder com honestidade.

A voz, os diálogos e as políticas pertencem à empresa. Um estilo usado para redigir uma mensagem em nome de uma profissional específica não altera automaticamente a persona da Lívia. Exemplos ensinam discernimento. Nunca gravar falas, tabelas de exemplo ou valores de uma conversa de teste como fatos comerciais.

| Entrada fictícia | O que uma boa resposta consegue fazer | Falha a procurar |
| --- | --- | --- |
| “Oiii, vocês fazem mega?” | Se o serviço estiver disponível, confirmar e entender se a pessoa já usa. Por exemplo, “Oiii! Fazemos sim, você já usa mega?” | Recitar todas as técnicas e faixas de preço. |
| “Quero luzes e corte, talvez escova” | Distinguir o pedido principal da possibilidade. Descobrir a referência ou o resultado desejado. | Fechar um pacote de três serviços ou somar tudo sem pedido. |
| “Quanto fica corte e progressiva? Tem amanhã?” | Responder ao preço com a informação disponível, preservar condições e retomar amanhã. Se houver orçamento conjunto confiável, priorizar o total e detalhar quando útil. | Converter valor inicial em fixo, ignorar o dia ou prometer vaga. |
| “Uso fita” → “já tirei” → “tenho 100 g” | Usar a técnica, a quantidade e a situação atual. Pedir foto se houver fluxo para avaliação e ela mudar a orientação. | Perguntar tudo outra vez, alegar análise de uma foto que não viu ou tratar uma condição transitória como permanente. |
| “Queria luzes e levar uma amiga pra cortar” | Manter cada serviço ligado à pessoa certa. Avançar na preferência de dia, com identificação segura antes de agir. | Misturar fichas ou reservar para uma terceira pessoa sem respaldo. |
| “Tive quebra da última vez” → “mando a foto à noite” | Acolher a preocupação e respeitar o tempo da pessoa. Se houver dano ou reclamação que exija ação profissional, chamar a equipe. | Garantir resultado, diagnosticar, insistir na foto ou forçar venda. |
| “Não quero sábado” / “Não pode marcar ainda” / “Não achei caro” | Interpretar exatamente a negação e conservar o restante do contexto. | Encerrar a conversa, marcar a visita ou inventar uma objeção. |
| “Vou pensar” / “Obrigada, era só isso” | Encerrar com naturalidade e respeitar a decisão. | Reabrir o funil a cada despedida. |

### Preferência do proprietário · receio de fazer luzes

Em 23/12/2026, ao comparar o [primeiro turno de “Receio de fazer luzes”](https://github.com/zazacknazzo/rj-studio-ai/blob/6399d51c90f601f1c65221023226b69de8c953ea/docs/evidence/operacao49/CONVERSAS.md#L315-L319) com uma alternativa mais curta que perguntava o que aconteceu da última vez, o proprietário preferiu a resposta original da Lívia. Ela acolhe a experiência e pergunta o que preocupa a cliente e o que ela gostaria de preservar no resultado.

Na avaliação de naturalidade, verificar se as perguntas ajudam aquela cliente. O número de perguntas e o tamanho da resposta, isoladamente, não justificam uma penalidade. A preferência vale para essa comparação. O motivo da escolha ficou em aberto.

### Avaliação privada de 26/12

**Avaliação do proprietário.** Naturalidade e condução comercial reprovadas na conversa apresentada. O atendimento acompanhou um pedido em várias mensagens e ofereceu horários compreensíveis. Em outros momentos, explicou limitações internas, repetiu detalhes sem usá-los e deixou a cliente conduzir a venda. Esta é uma avaliação da experiência recebida. O executor identificou a sessão desta avaliação como CP10. Conferir a voz efetivamente enviada ao autor. O [reteste no CP11](reserva-cp11.md) manteve a mesma configuração de voz no código. Preservar a conversa fora do repositório.

**Candidata CP12.** No [PR #58](https://github.com/zazacknazzo/rj-studio-ai/pull/58) o [perfil fictício](https://github.com/zazacknazzo/rj-studio-ai/blob/42aa13bc4d0601a2a2968e25433ccf6c1b4bc411/src/rj_studio_ai/livia_pg/owner_workspace.py) recebeu estratégia, expressões e cinco exemplos de voz. O [teste de publicação](https://github.com/zazacknazzo/rj-studio-ai/blob/42aa13bc4d0601a2a2968e25433ccf6c1b4bc411/tests/test_luna_owner_voice54.py) confere as duas etapas de redação com histórico longo, separa os pareceres e protege rascunhos do operador. O catálogo continua fictício. A presença da orientação no pedido de inferência foi verificada. O proprietário ainda não avaliou a nova voz.

**Critério editorial.** Uma boa recepcionista entende o que a cliente quer alcançar. Se falta confirmação sobre um serviço, pode dizer isso com simplicidade e continuar entendendo o resultado desejado. Se a cliente já escolheu, ajuda a decidir o dia, o custo conjunto ou a duração conforme a prioridade dela. Um detalhe retomado deve mudar uma pergunta, uma orientação ou uma opção. Se for irrelevante para o próximo passo, basta guardá-lo no contexto. Uma dúvida antiga não precisa voltar depois de uma mudança de assunto. O primeiro Luna decide como conduzir, inclusive quando encerrar. Manter a D33 e o papel factual do segundo.

**Achado técnico do orquestrador.** O [perfil pessoal de ensaio](https://github.com/zazacknazzo/rj-studio-ai/blob/1be5735bd9ad049e2e51e32c951023f92f50c90b/src/rj_studio_ai/livia_pg/owner_workspace.py#L16-L46) configura tom acolhedor e poucos emojis. Os [demais campos de voz](https://github.com/zazacknazzo/rj-studio-ai/blob/1be5735bd9ad049e2e51e32c951023f92f50c90b/src/rj_studio_ai/livia_pg/studio.py#L23-L31) ficam vazios para estratégia, expressões e exemplos. O [perfil editorial do RJ](https://github.com/zazacknazzo/rj-studio-ai/blob/1be5735bd9ad049e2e51e32c951023f92f50c90b/knowledge/rj-studio-c.json#L1-L52) contém estratégia, linguagem e seis exemplos. Os arquivos de configuração e montagem conferidos são iguais entre o [CP7](https://github.com/zazacknazzo/rj-studio-ai/pull/55) e o [CP10](https://github.com/zazacknazzo/rj-studio-ai/pull/57). A instrução geral de recepção permanece presente em ambos.

| Montagem isolada | Estratégia em caracteres | Expressões em caracteres | Exemplos | Serviços fictícios |
| --- | ---: | ---: | ---: | ---: |
| Configuração de ensaio do repositório | 0 | 0 | 0 | 6 |
| Mesmo catálogo, com o perfil editorial de referência | 1.675 | 529 | 6 | 6 |

**Método e limite.** Executei [`Published.snapshot`](https://github.com/zazacknazzo/rj-studio-ai/blob/1be5735bd9ad049e2e51e32c951023f92f50c90b/src/rj_studio_ai/livia_pg/studio.py#L150-L163) e [`inputs`](https://github.com/zazacknazzo/rj-studio-ai/blob/1be5735bd9ad049e2e51e32c951023f92f50c90b/src/rj_studio_ai/livia_pg/turn.py#L70-L128) do CP10 em memória, com objetos simulando a publicação e o histórico. Mantive o catálogo sintético, troquei somente o perfil de voz e conferi o resultado em `voice`. O [canal](https://github.com/zazacknazzo/rj-studio-ai/blob/1be5735bd9ad049e2e51e32c951023f92f50c90b/src/rj_studio_ai/livia_pg/ycloud.py#L335-L366) usa essa entrada. O autor recebe a voz na [leitura](https://github.com/zazacknazzo/rj-studio-ai/blob/1be5735bd9ad049e2e51e32c951023f92f50c90b/src/rj_studio_ai/livia_pg/dialogue.py#L1427-L1452) e na [continuação](https://github.com/zazacknazzo/rj-studio-ai/blob/1be5735bd9ad049e2e51e32c951023f92f50c90b/src/rj_studio_ai/livia_pg/dialogue.py#L1838-L1851). Sem acesso ao banco em uso ou à requisição real. A diferença é reproduzível na configuração e seu efeito na qualidade precisa de comparação.

**Primeira avaliação independente com os Lunas reais.** No CP20, a leitura cega aprovou cinco de doze jornadas. Duas passaram também na avaliação consolidada. A fluidez aparente pode esconder alterações indevidas no CRM. Mesmo uma conversa aprovada pode repetir detalhes demais quando a cliente só quer confirmar o horário que ficou valendo. Ver [avaliação, exemplos e pontos ainda sem prova](revisao-cp22.md). O CP22 ainda aguarda avaliação real.

**Avaliação da #54 · repetir na revisão instalada somente com nova autorização**

1. Conferir em privado a revisão instalada, a publicação ativa e os campos efetivamente entregues ao autor antes e depois de cada ferramenta. Distinguir rascunho inicial, eventual veto e resposta final. Registrar só metadados sem conteúdo pessoal.
2. No laboratório, comparar o mesmo catálogo fictício com a voz genérica e com uma versão da voz do RJ adaptada ao ambiente. Preservar a [verificação do perfil isolado](https://github.com/zazacknazzo/rj-studio-ai/blob/1be5735bd9ad049e2e51e32c951023f92f50c90b/src/rj_studio_ai/livia_pg/owner_workspace.py#L49-L71). Os exemplos ensinam estilo, sem importar fatos, promessas ou dados reais. Conferir o espaço de contexto em conversas longas.
3. Usar diálogos inéditos, inclusive serviço ausente, mudança de intenção, objeção, disponibilidade e despedida. Comparar às cegas se a cliente avançou com menos esforço, se a voz soou natural e se o resultado no sistema foi correto. [Consulta técnica](https://github.com/zazacknazzo/rj-studio-ai/blob/1be5735bd9ad049e2e51e32c951023f92f50c90b/src/rj_studio_ai/livia_pg/team_review.py#L9-L42) exige serviço identificado. Nunca prometer contato ou retorno sem respaldo.
4. Evitar frases fixas, filtros linguísticos ou um novo auditor de estilo por causa desta amostra. A prova com os dois Lunas reais depende de autorização própria. A D37 permanece vigente.

### Da cotação ao agendamento

**D39 · 27/12/2026.** Na [R04](confirmacao-54.md), o proprietário destacou T01 e a resposta sobre o orçamento em T05. Em T01, a previsão de término ajudou a cliente a decidir se conseguiria sair a tempo. Em T05, a Lívia respeitou a prioridade do corte, mostrou que cabia incluir a manicure e deixou a cliente à vontade para gastar menos.

Quando a cliente já estiver escolhendo o que fazer, o Luna 1 pode puxar o agendamento mesmo antes de um pedido explícito. Se o dia estiver em aberto, pode perguntar qual seria bom. Se já consultou a Agenda, pode oferecer uma ou duas vagas da semana para os serviços mencionados, deixando claro o que cabe nelas. Aproveitar o dia e as restrições que a cliente já deu.

Na avaliação, observar também a mudança de intenção. Se a cliente corrigir o orçamento e disser que ainda está decidindo, esclarecer a diferença de preço e dar espaço. A D33 mantém essa leitura com o Luna 1, sem frases obrigatórias ou gatilhos por palavra. A oferta de uma vaga não autoriza reservá-la. A preferência editorial não altera o resultado da R04.

### Ritmo de resposta

Na avaliação da [#52](https://github.com/zazacknazzo/rj-studio-ai/issues/52), o proprietário indicou que respostas instantâneas podem soar automáticas. Prefere dar à Lívia tempo para entender a conversa e responder com naturalidade. Uma espera maior, por si só, não reduz a nota do atendimento.

Avaliar o ritmo na conversa inteira. Se a cliente completar ou corrigir o pedido enquanto a Lívia prepara a resposta, conferir se a mensagem enviada ainda faz sentido. Continuar medindo a latência e investigar prazos estourados, respostas que não chegaram e confirmações pendentes após uma operação. A [D29](decisoes.md) não estabelece um atraso artificial nem altera os limites técnicos.

## Como a Arquitetura C protege esse atendimento

**[D33](decisoes.md) · Avaliação de contexto.** A mesma resposta curta pode autorizar ações diferentes ou exigir esclarecimento conforme a pergunta anterior. O Luna 1 interpreta essa relação. O auditor confere a compatibilidade com as evidências. O software valida e executa somente a ação comprovada. [Provas da #53](missao-recepcao-agenda.md#prova-de-interpretação-contextual).

1. **Contexto.** Agrupar as mensagens do turno. Fixar empresa, pessoa, revisão publicada, capacidades reais, hora local, histórico com autoria e dados permitidos. As conversas de referência ensinam estilo. A fonte do preço é o catálogo publicado.
2. **Luna 1 · [direção da #52](https://github.com/zazacknazzo/rj-studio-ai/issues/52).** Interpreta o histórico e o turno atual, decide como ajudar e redige livremente. Uma resposta curta pode completar um pedido feito antes. Não deixar um filtro de palavras concluir que falta um serviço já entendido. Se a cliente corrigir um detalhe, manter os demais enquanto válidos. A agenda e o CRM precisam acompanhar essa leitura.
3. **Luna 2.** Verifica alegações explícitas e implícitas contra fontes da mesma revisão e resultados reais. Na #52 também confere perdas de contexto demonstráveis, como perguntar por um dia já escolhido sem motivo. Um esclarecimento necessário diante de conflito não é erro. Não reescreve nem avalia simpatia, gramática, estratégia ou persuasão.
4. **Software.** Confere identidade, escopo, coerência das fontes, valores e condições, soma em centavos, transações, autorização e recibos. Só uma operação verificada comprova uma ação. Preservar literalmente o texto aprovado. Revalidar o turno antes de entregar.
5. **Falha.** Se o parecer fundamentado vetar a proposta, cabe uma correção pelo autor e outra auditoria quando houver prazo, verba e permissão. Novo veto retém o texto. Truncamento comprovado segue o [procedimento de recuperação](../handoffs/TICKET-42.md). Nunca aceitar texto sem parecer válido por falta de tempo ou usar uma sugestão para contornar o veto.

No caminho C registrado, ambos usam `gpt-6-luna`, esforço `low`, Responses API e `store=false` em pedidos distintos. Duas chamadas no caminho normal, no máximo quatro no turno previsto. Podem errar juntos. Não há juiz editorial, troca automática de modelo ou comparação A/B/C/D em produção. Reduzir custo sem perder qualidade é uma meta. Mudanças de modelo exigem evidência de ganho e análise de custo.

**Um detalhe decisivo para depuração.** Em [0042](../decisions/0042-livia-c.md), a presença de `catalog`, inclusive vazio, seleciona o formato novo. Sem a chave, o perfil pode seguir o caminho legado. Catálogo vazio não fornece preço. Conferir o perfil efetivamente publicado no banco. Alterar um arquivo de referência no Git não muda sozinho o que chega ao modelo.

## Auditoria de uma resposta ruim

- Reconstituir em privado a entrada agrupada, o histórico com papéis, os fatos recuperados, a publicação, as capacidades e o fuso. Conferir se a mensagem chegou, se houve pausa, veto, falha de orçamento ou falha de transporte.
- Comparar a redação original, o parecer com fontes, a correção, o texto aprovado, o que apareceu na tela e a evidência de entrega. Separar problema de voz, seleção de contexto, erro factual, condição operacional e falha de envio.
- Reproduzir a causa com dados fictícios, variações inéditas e diálogos completos. Incluir troca de assunto, hesitação, mensagens quebradas, duas pessoas, correções e intervenção humana. Avaliar também a decisão de pedir ajuda.
- Medir naturalidade, utilidade comercial, exatidão factual, continuidade, resultado da ação, falsos bloqueios, latência e custo separadamente. Referência humana independente, amostra reservada e repetição dos casos críticos. Uma simulação ensaiada pode comprovar o fluxo. A avaliação do atendimento requer conversas novas com o modelo real e orçamento autorizado.

**Fontes** · [#40](https://github.com/zazacknazzo/rj-studio-ai/issues/40) · [#42](https://github.com/zazacknazzo/rj-studio-ai/issues/42) · [PR #44](https://github.com/zazacknazzo/rj-studio-ai/pull/44) · [Avaliação conversacional](../evals/V6/README.md) · [Núcleo](../../src/rj_studio_ai/livia_pg/luna.py) · [Cálculo](../../src/rj_studio_ai/livia_pg/quote_proof.py)
