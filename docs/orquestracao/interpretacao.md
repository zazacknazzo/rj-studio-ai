# O que o Luna interpreta e o que o sistema decide

[Contraprovas e 20 cenários](contraprovas-interpretacao.md) · [Atendimento](atendimento.md) · [Estado](estado.md) · [Próximos passos](proximos-passos.md)

## Continuidade entre turnos

**Direção vigente desde 24/12/2026 · [D28](decisoes.md) e [missão #52](https://github.com/zazacknazzo/rj-studio-ai/issues/52).** A interpretação integral cabe ao primeiro Luna. Isso inclui a referência implícita a um pedido anterior, as mudanças de objetivo, as preferências que continuam válidas e a forma de perguntar quando existe dúvida. O servidor fornece contexto, resolve a referência autorizada contra dados reais, consulta ferramentas, confere permissões e executa uma vez. O Luna 2 protege fatos, compromissos e coerência objetiva, sem escolher a voz da Lívia.

**Por que a #51 falhou.** Em [3bb814f](estado.md#revisão-de-3bb814f), [a preparação da agenda](https://github.com/zazacknazzo/rj-studio-ai/blob/3bb814f8fed00824225fdb374b3e53d74d390e97/src/rj_studio_ai/livia_pg/turn.py#L262-L295) pode anteceder a interpretação do autor. A [busca por termos cadastrados](https://github.com/zazacknazzo/rj-studio-ai/blob/3bb814f8fed00824225fdb374b3e53d74d390e97/src/rj_studio_ai/livia_pg/agenda_catalog.py#L59-L73) reconhece os nomes oficiais de dois serviços, mas não recuperou o par para uma expressão informal no catálogo de teste. Uma [indicação de serviço ausente](https://github.com/zazacknazzo/rj-studio-ai/blob/3bb814f8fed00824225fdb374b3e53d74d390e97/src/rj_studio_ai/livia_pg/agenda_chat.py#L1379-L1410) chega à [orientação do autor](https://github.com/zazacknazzo/rj-studio-ai/blob/3bb814f8fed00824225fdb374b3e53d74d390e97/src/rj_studio_ai/livia_pg/luna.py#L457-L470). A cotação já identificara ambos. A auditoria factual deixou passar respostas verdadeiras que ignoravam o objetivo em curso. A leitura comercial posterior não recuperou a conversa para a cliente.

**Critério de engenharia.** A busca pode sugerir itens. Não pode concluir sozinha que a cliente ainda precisa explicar o que deseja. O modelo usa a conversa e propõe serviços, pessoas, datas, restrições e operação. Conservar o vínculo com os turnos relevantes. Uma cotação anterior pode identificar o serviço sem autorizar uma reserva. Resolver no servidor intervalos, fuso, duração, preços, identidade, conflito de horário, consentimento e idempotência. Repetir a prova em agenda própria e solicitação com agenda externa, respeitando a autoridade de cada uma.

**Como reprovar uma solução aparente.** Mudar as palavras e o catálogo sem mudar o objetivo. Depois manter a frase final e mudar o histórico para exigir outra ação. Comparar interpretação, pergunta feita, resultado das ferramentas, escrita e resposta. Uma nova lista de exemplos seria barata de incluir e falharia na próxima formulação inédita. A solução escolhida exige medir custo e latência do contexto e das ferramentas. Registrar falhas e falsos bloqueios, preservar os limites da operação e a reversão.

## Histórico da investigação anterior à #51

**Parecer do orquestrador em 23/12/2026.** Base [PR #50, revisão 6399d51](https://github.com/zazacknazzo/rj-studio-ai/blob/6399d51c90f601f1c65221023226b69de8c953ea/docs/handoffs/TICKET-49.md). A [missão #51](https://github.com/zazacknazzo/rj-studio-ai/issues/51) leva esta investigação à implementação em homologação, conforme a [D27](decisoes.md). São dois Lunas. A alternativa de uma inferência preparatória adicional discutida abaixo fica fora do escopo. A comparação começa em observação e prossegue com aplicação completa em cópia descartável. A publicação da missão não comprova a entrega nem autoriza gastos ou operação real.

## Recomendação

Manter a [Arquitetura C](https://github.com/zazacknazzo/rj-studio-ai/blob/6399d51c90f601f1c65221023226b69de8c953ea/docs/decisions/0042-livia-c.md). O primeiro Luna interpreta a intenção e escreve com liberdade. O segundo confere fatos e compromissos contra fontes autorizadas. O servidor decide quais dados podem ser usados, calcula, valida as permissões, aplica mudanças e registra o resultado.

O primeiro alvo é o atendimento com **Salon Soft oficial**. Corrigir a interpretação de retornos e mudanças de serviço, a conferência de valores e o registro das cotações no canal. A agenda própria continua em homologação separada. Não há evidência para ativar um terceiro modelo em todas as conversas.

**Por que mudar.** Em [20 cenários dirigidos](contraprovas-interpretacao.md#1-uma-mesma-intenção-escrita-de-formas-diferentes), cinco mantiveram ou criaram retorno indevido e dois perderam interesse comercial. Mudar a posição de “não” ou separar uma pergunta em outra mensagem mudou o estado do CRM. Também há [problemas independentes da compreensão do texto](contraprovas-interpretacao.md#3-valor-informado-valor-aprovado-e-valor-registrado) que exigem corrigir o código. Os ensaios não comparam um Luna real com as regras.

## 1. Por que só mexer no prompt não resolve

| Momento na revisão examinada | Comportamento observado | Consequência |
| --- | --- | --- |
| [Entrada do canal](https://github.com/zazacknazzo/rj-studio-ai/blob/6399d51c90f601f1c65221023226b69de8c953ea/src/rj_studio_ai/ycloud_live.py#L210-L228) e [observação do CRM](https://github.com/zazacknazzo/rj-studio-ai/blob/6399d51c90f601f1c65221023226b69de8c953ea/src/rj_studio_ai/livia_pg/crm.py#L161-L240) | A recepção da mensagem pode identificar a pessoa, gravar oportunidades e extrair memória antes do modelo. A [fila](https://github.com/zazacknazzo/rj-studio-ai/blob/6399d51c90f601f1c65221023226b69de8c953ea/src/rj_studio_ai/livia_pg/tasks.py#L78-L176) também lê a conversa em busca de retornos. | Uma resposta perfeita pode coexistir com uma tarefa errada. Mudar só a extração de oportunidades ainda deixa outra leitura de contato na fila. |
| [Seleção de contexto](https://github.com/zazacknazzo/rj-studio-ai/blob/6399d51c90f601f1c65221023226b69de8c953ea/src/rj_studio_ai/livia_pg/memory.py#L695-L804) | A busca de episódios depende de um filtro textual. Um sinal de terceiro pode remover o histórico. | Uma busca vetorial melhor só ajuda se a consulta chegar até ela. Não remover a proteção de identidade para melhorar a lembrança. |
| [Preparação do canal](https://github.com/zazacknazzo/rj-studio-ai/blob/6399d51c90f601f1c65221023226b69de8c953ea/src/rj_studio_ai/livia_pg/ycloud.py#L319-L362) | Quando a agenda interna está autorizada, a consulta, o [aceite e a gravação](https://github.com/zazacknazzo/rj-studio-ai/blob/6399d51c90f601f1c65221023226b69de8c953ea/src/rj_studio_ai/livia_pg/agenda_chat.py#L653-L699) podem ocorrer antes da geração. | Um parecer posterior do autor chega tarde para impedir a ação. A correção de redação deve reutilizar o mesmo recibo. |
| [Agenda externa](https://github.com/zazacknazzo/rj-studio-ai/blob/6399d51c90f601f1c65221023226b69de8c953ea/src/rj_studio_ai/livia_pg/ycloud.py#L505-L542) | O autor já pode devolver [grupos de preço, pedido, escopo e texto](https://github.com/zazacknazzo/rj-studio-ai/blob/6399d51c90f601f1c65221023226b69de8c953ea/src/rj_studio_ai/livia_pg/luna.py#L172-L265) sob [contrato estruturado](https://github.com/zazacknazzo/rj-studio-ai/blob/6399d51c90f601f1c65221023226b69de8c953ea/src/rj_studio_ai/livia_pg/luna.py#L649-L671). No modo interno o formato é diferente. | O caminho externo permite testar interpretações extras junto com a redação. Sugestões e simulação não adquirem permissão de agir. |
| [Depois da resposta](https://github.com/zazacknazzo/rj-studio-ai/blob/6399d51c90f601f1c65221023226b69de8c953ea/src/rj_studio_ai/livia_pg/desk.py#L144-L155) | No canal, o registro privado guarda menos dados que no [simulador](https://github.com/zazacknazzo/rj-studio-ai/blob/6399d51c90f601f1c65221023226b69de8c953ea/src/rj_studio_ai/livia_pg/turn.py#L318-L321). O [CRM](https://github.com/zazacknazzo/rj-studio-ai/blob/6399d51c90f601f1c65221023226b69de8c953ea/src/rj_studio_ai/livia_pg/crm_leads.py#L389-L435) só reconhece certos tipos de prova da agenda. | A cotação aprovada de R$ 90 no modo externo não avançou na ficha no teste isolado. Corrigir a passagem da prova antes de confiar na demonstração. |

## 2. Divisão proposta

| Área | Luna 1 interpreta ou sugere | O software mantém sob controle |
| --- | --- | --- |
| Voz e venda | Tom, ritmo, extensão, forma de acolher, perguntas, objeção, próximo passo ou encerramento. Pode fazer duas perguntas úteis. | Aplicar configuração publicada, limites reais do canal e regras de intervenção. Evitar penalizar comprimento ou número de perguntas isoladamente. |
| Assunto e oportunidade | Diferenciar pergunta, comparação, interesse, hipótese, recusa, substituição e desistência por serviço. Entender fragmentos e sinônimos. | Vincular item e variante ao catálogo vigente. Manter uma oportunidade coerente por pessoa e serviço, preservar ação humana e histórico. |
| Retorno e contato | Identificar quem vai chamar quem, quando, sobre qual serviço, se há condição e se a pessoa mudou de ideia. | Impor PARE, pausas e intervenções imediatamente. Permissão limitada ao escopo, revogação prioritária, data local, vencimento e tarefa única. Nenhuma tarefa dispara mensagem por si. |
| Dados da cliente | Distinguir apresentação, profissão, relação com terceiro e preferência de tratamento. Sugerir campo e trecho original. | Resolver vínculo, origem, acesso, validade do campo e conflitos. Um nome não autentica a pessoa. Telefone compartilhado ou dúvida restringe o acesso. |
| Memória | Distinguir informação atual da anterior, exceção temporária de preferência duradoura, correção de complemento. | Permitir apenas campos configurados e dados necessários, normalizar valor, aplicar escopo, revisão humana, expiração e exclusão. Não gravar condição sensível por inferência. |
| Busca de histórico | Reconhecer continuação e escolher qual lembrança autorizada ajuda. Esclarecer quando há mais de uma possibilidade. | Restringir consulta antes da recuperação. Confirmar pessoa, visita concluída, origem e permissão. Informações revogadas ou invisíveis não chegam ao modelo. |
| Preço | Identificar grupo, variante pretendida, se a cliente quer total ou comparação, verba própria ou desconto. | Resolver ID e quantidade, somar centavos, distinguir preço fixo, inicial, faixa e avaliação. Desconto somente conforme política aprovada. Conferir cada valor atribuído ao salão. |
| Datas e agenda | Distinguir “depois de amanhã” de “amanhã depois de 15h”, chegada, horário de saída, inclusão do limite, profissional e beneficiário. | Resolver calendário no fuso da empresa, duração, disponibilidade e conflitos. Enquanto o Salon Soft for oficial, só coletar preferências para a equipe. |
| Consentimento | Diferenciar preferência, pergunta, aceite condicionado ou inequívoco, alvo e intenção de alterar. | Requerer operação permitida, oferta entregue, versão válida, identidade, escopo e aceite inequívoco da visita inteira. Revalidar e gravar uma vez. Sem prova, esclarecer. |
| Risco e atendimento humano | Reconhecer frustração, pedido indireto de ajuda ou desconforto e sugerir encaminhamento adicional. | Bloqueios obrigatórios independem do modelo. Manter pausa, equipe, audiência, janela, orçamento, destinatário, autorização de envio, tentativas e reconciliação. |

**Luna 2** verifica afirmações, inclusive implícitas, sobre o salão, compromissos e operações, composição de orçamento e aderência às fontes. Pode sinalizar contradição com a cliente. Não recebe credenciais, não decide preço, não executa ações e não julga simpatia. Não usar a aprovação de uma mensagem como prova de que os campos internos foram revisados. Se a interpretação precisar de verificação, enviar proposições específicas com suas referências e exigir parecer explícito por proposição.

## 3. Como aplicar sem perder a naturalidade

### Exemplo de uma única mensagem com três intenções

Há dois retornos abertos, um sobre corte e outro sobre escova. A cliente escreve “Não quero mais a escova. Quanto tá o corte? Me chama não, eu aviso.”

| Trecho que sustenta a leitura | Proposta do Luna | Consequência decidida pelo servidor |
| --- | --- | --- |
| “Não quero mais a escova” | Retirada comercial de escova | Retirar a oportunidade automática pertinente. Preservar eventuais reservas, registros históricos e edições humanas. |
| “Quanto tá o corte?” | Orçar somente corte | Calcular pelo catálogo. A pergunta não reserva. Marcar cotado só com o texto e o aceite correspondentes. |
| “Me chama não, eu aviso” | Cliente assume o próximo contato | Impedir retornos ativos dessa conversa no escopo indicado. Não tratar como autorização para mensagem futura nem extrapolar automaticamente para exclusão dos dados. |

Com o preço fixo fictício usado no teste, uma possibilidade seria “O corte fica R$ 90. Pode deixar, espero você me chamar.” Se houver dúvida sobre a recusa, proteger o contato primeiro. Se houver bloqueio geral de mensagens, nem essa resposta deve sair. O exemplo não vira um texto obrigatório.

### Informação mínima por proposta

Aproveitar a resposta estruturada do primeiro Luna no modo externo. Acrescentar opcionalmente, por sinalizador do servidor, uma lista curta de eventos. Permitir lista vazia, ausência de item e ambiguidade. Usar categorias limitadas e tipadas. A tabela apresenta os campos sugeridos para cada evento.

| Campo | Significado |
| --- | --- |
| Tipo e alvo | Interesse, retirada, pedido ou recusa de retorno, correção de preferência, consulta. Referência curta do catálogo ou tópico permitido. |
| Pessoa e escopo | Própria, terceiro ou incerta. Serviço específico, conversa toda ou escopo incerto. |
| Fonte | Referência opaca à mensagem autorizada e trecho verificável com negação, condição e contexto. Um trecho anterior pode identificar o assunto, mas não renovar autorização. |
| Tempo e condição | Expressão original, relação temporal e condicionantes. Distinguir prazo, preferência temporária e ausência de data. |
| Incerteza | Motivo de dúvida ou conflito. Evitar confiança numérica inventada como permissão de escrita. |

Empresa, pessoa efetiva, destinatário, saldo, revisão, permissões, IDs persistentes e data final são resolvidos pelo servidor. O texto pode ser citado exatamente e ainda assim estar mal interpretado. Referência válida é necessária, mas insuficiente para autorizar uma ação.

### Quando o dado passa a valer

1. **No recebimento.** Autenticar, deduplicar e registrar a fala com ordem original. Aplicar pausa e bloqueios explícitos antes de qualquer IA. Marcar como pendente de revalidação o retorno potencialmente afetado por nova fala, até incorporar o turno. Uma mensagem social não deve apagar um compromisso. Evitar rede externa dentro da transação.
2. **Antes da geração.** Agrupar mensagens elegíveis, retirar dados obsoletos e montar contexto mínimo com escopo verificado. Se o histórico for duvidoso, não o expor. O modelo pode interpretar a fala corrente sem obter dados de outra ficha.
3. **Na proposta.** Gerar texto natural e eventos por serviço. Validar estrutura, trechos, versões, vínculos, catálogo e consistência. Separar a mudança declarada pela cliente de qualquer compromisso oferecido pela Lívia. Atualizar cada assunto por uma única rotina compartilhada com a fila. Uma correção de texto não repete os efeitos.
4. **Diante de conflito ou indisponibilidade.** Uma recusa de contato impede a retomada enquanto houver dúvida, inclusive se a IA falhar. Um simples veto editorial ou falha de transporte não desfaz a recusa. Conflito entre modelo e regra nunca libera contato, dados de terceiro ou reserva. Encaminhar dúvidas com efeito material à recepção e preservar o restante da conversa. Em modo manual ou sem orçamento, manter o registro bruto protegido, sem inferência obrigatória.
5. **Na confirmação.** Aplicar mudanças reversíveis sustentadas pela fala uma única vez, com chave por empresa, conversa, entrada agrupada, assunto e tipo de efeito. Rejeitar resultado atrasado após edição, troca de titular, nova mensagem ou revogação. Uma promessa da empresa ou cotação comunicada depende do evento de saída correto. Visita gravada depende do recibo da operação, mesmo quando a confirmação de saída falha.
6. **Na entrega e na retomada.** Separar aceite do transporte, entrega ao aparelho e leitura. Se o resultado ficar incerto, reconciliar antes de prosseguir. Uma sugestão não enviada não vira venda nem compromisso. Se a equipe editar a resposta, conferir o conteúdo efetivamente enviado.

## 4. O que corrigir antes de transferir responsabilidades

**Primeiro, proteger o preço.** Quando o texto diz que o corte custa R$ 99 e o catálogo traz R$ 90, o software detecta a divergência se o grupo for informado. Com grupo vazio e auditor programado para errar, o mesmo texto passou. Ver os [controles positivos e negativos](contraprovas-interpretacao.md#conferência-do-valor). A validação não pode depender exclusivamente de o autor ter preenchido o cálculo nem da concordância do auditor. Para cada preço oferecido, exigir uma prova compatível com a publicação e com a fala final. Distinguir um preço do salão do orçamento da cliente. Se o vínculo não puder ser demonstrado, reter o preço, corrigir ou responder sem ofertá-lo. Preservar a liberdade do restante da frase.

**Unificar a prova de cotação.** Associar ao texto autorizado uma prova mínima versionada com referências de serviço e variante, quantidade, modalidade, valor, versão de catálogo, entrada, revisão de saída e resumo criptográfico do texto. A validação deve distinguir oferta implícita e cotação explícita. Consumir uma vez após o aceite do envio correspondente. Se uma oportunidade tiver mudado enquanto o provedor respondia, preservar o evento histórico sem reabrir a oportunidade antiga. Não guardar rascunhos ou diagnósticos completos no canal como atalho.

**Rever a busca antes do Luna.** Para o RJ, testar uma busca local barata sobre a mensagem atual e a última referência autorizada da cliente mesmo quando faltar a palavra-gatilho. Comparar com o filtro atual. Só recuperar conteúdo de uma visita verificada da própria ficha, dentro da finalidade permitida. Na ambiguidade, usar um pedido de esclarecimento sem exibir opções privadas. Separar tecnicamente “sem histórico autorizado” de “o texto não parece se referir ao passado”. Uma conversa sobre vender esmalte não vira pergunta sobre disponibilidade de agenda. Uma lembrança de uso não comprova estoque.

**Tratar a agenda própria separadamente.** Enquanto a consulta e o aceite precederem a geração, não transferir a interpretação de um comando que grava para uma etapa posterior. Na homologação, testar primeiro a separação entre consulta sem efeito e escrita. Se o pedido exigir dados ainda desconhecidos, comparar uma consulta preparatória local com uma etapa semântica anterior, apenas em ambiente isolado. Quando uma oferta já existir, guardar também o tipo de pergunta entregue. “Prefiro às 14h” depois de uma pergunta sobre preferência não tem o mesmo valor que uma resposta a “Posso reservar o corte às 14h?”. Falta de prova exige esclarecimento. Se uma alteração foi gravada, reutilizar o recibo e preservar a visita mesmo que falhe a mensagem.

## 5. Decisão de custo e qualidade

| Alternativa | Ganho e restrição | Parecer |
| --- | --- | --- |
| Ampliar somente as regras | Bom para datas formais, valores, bloqueios inequívocos e erros locais. Escopo de negações e mudança de assunto continuam frágeis. | Corrigir imediatamente os itens verificáveis. Evitar uma lista interminável de sinônimos como solução central. |
| Acrescentar eventos ao autor existente | Mantém duas chamadas usuais no fluxo de agenda externa e pode entregar fala e classificação juntas. Aumenta a saída e pode afetar a qualidade do texto. Não recupera retroativamente contexto omitido. | Primeira experiência, em modo de observação, sem escrita por IA. Medir se o autor ainda conversa bem. |
| Antecipar uma chamada específica de interpretação | Pode orientar seleção de contexto, consulta de agenda e ações antes de escrever. Soma custo, latência, obrigações de controle e um novo ponto de falha. | Avaliar só para rotas cuja dependência anterior se prove relevante e onde as duas chamadas não bastem. |
| Dar autoridade direta ao modelo ou promover o auditor a executor | Um erro de leitura ou de contexto pode se tornar um efeito real, e a revisão perde independência. | Descartar. |

No fluxo normal atual há duas chamadas e, com correção, até quatro. A saída de cada uma está [limitada a 1.024 tokens](https://github.com/zazacknazzo/rj-studio-ai/blob/6399d51c90f601f1c65221023226b69de8c953ea/src/rj_studio_ai/livia_pg/luna.py#L272-L291). Um campo adicional pode deslocar o texto ou aumentar correções. O [protocolo do canal](https://github.com/zazacknazzo/rj-studio-ai/blob/6399d51c90f601f1c65221023226b69de8c953ea/src/rj_studio_ai/ycloud_policy.py#L142-L191) vincula geração, auditoria, correção e nova auditoria às reservas. Uma fase anterior precisaria de finalidade, contabilização, prazo, autorização e testes próprios. Nunca reutilizar uma finalidade existente para uma chamada a mais.

No exemplo de [teto técnico de 1.000 chamadas](https://github.com/zazacknazzo/rj-studio-ai/blob/6399d51c90f601f1c65221023226b69de8c953ea/docs/evidence/operacao49/OPERACAO.md), o máximo teórico sem correções cai de 500 turnos de duas chamadas para 333 de três. Se 20% dos turnos tivessem uma chamada adicional, seriam cerca de 454 turnos. Não há estimativa de custo em reais nem de desempenho da proposta sem medir consumo e qualidade. A franquia do WhatsApp é separada.

## 6. Ordem de execução e critérios de aprovação

1. **Sem IA paga.** Reproduzir no PostgreSQL e no canal simulado o [caderno de testes](contraprovas-interpretacao.md). Corrigir as duas lacunas de preço, as recusas de retorno e a interpretação de “amanhã depois de”. Validar paridade entre simulação, agenda externa e agenda interna, inclusive quando o auditor erra, sem transformar a cotação em reserva.
2. **Teste de contrato.** Simular propostas vazias, inválidas, duplicadas, contraditórias, referentes a um terceiro ou apoiadas em texto antigo. Exercitar falha após gravação, reinício, troca de profissional, retomada após pausa, edição humana, exclusão, mensagens fragmentadas e chegada fora de ordem. As funções de validação devem passar mesmo sem modelo. Parar a promoção se houver contato indevido, acesso cruzado, preço incorreto aprovado no teste, reserva sem aceite ou operação duplicada.
3. **Comparação privada com autorização específica.** Congelar o commit e a publicação. Comparar o fluxo atual com o autor enriquecido nas mesmas conversas fictícias inéditas e com saídas capturadas. O novo interpretador propõe, uma única implementação vigente grava no laboratório. Em uma cópia separada, conferir o estado que as propostas produziriam. O julgamento deve usar correção por serviço, retorno indevido, contato perdido, recuperação da memória adequada, reserva correta, falsos bloqueios, cobertura da auditoria, resolução completa, custo por caso e latência mediana e p95. Separar turnos encaminhados corretamente e casos parciais. Relatar contagens e denominadores.
4. **Voz.** Isaac e a recepção comparam os diálogos completos em ordem alternada, sem rótulo de versão. Aceitar empate ou rejeição de ambos. Registrar o primeiro turno que mudariam e o motivo. Considerar a [preferência em “Receio de fazer luzes”](atendimento.md#voz-do-rj-studio). Não usar tamanho, número de perguntas ou emoji como substituto de qualidade. A aprovação editorial não compensa falha operacional.
5. **Adoção reversível.** Se houver ganho consistente, liberar primeiro campos e oportunidades revisáveis sob controle da equipe. Proteger ações de contato, permissão, exclusão e agenda por critérios próprios. Reverter o uso das propostas por configuração se houver regressão. Não reativar retornos suspensos, apagar recibos ou repetir envios ao voltar. Documentar eventual alteração em relação às decisões [0044](https://github.com/zazacknazzo/rj-studio-ai/blob/6399d51c90f601f1c65221023226b69de8c953ea/docs/decisions/0044-memoria.md) e [0045](https://github.com/zazacknazzo/rj-studio-ai/blob/6399d51c90f601f1c65221023226b69de8c953ea/docs/decisions/0045-operacao.md) antes de ativar. O piloto real mantém aprovação separada.

## Referências técnicas externas

- [OpenAI · Structured Outputs](https://developers.openai.com/api/docs/guides/structured-outputs) explica que uma resposta pode respeitar o esquema e ainda conter erros. A saída vazia deve ser uma possibilidade legítima.
- [OpenAI · Function calling](https://developers.openai.com/api/docs/guides/function-calling) recomenda manter no código os argumentos já conhecidos e reduzir estados inválidos.
- [OWASP · Excessive Agency](https://genai.owasp.org/llmrisk/llm062025-excessive-agency/) orienta aplicar a autorização no sistema que executa a operação e limitar privilégios.
- [OpenAI · Evaluation best practices](https://developers.openai.com/api/docs/guides/evaluation-best-practices) fundamenta a comparação pareada, a separação de critérios e a calibração com avaliação humana.
- [Anthropic · Building effective agents](https://www.anthropic.com/research/building-effective-agents) discute quando decompor uma tarefa e como ponderar o custo e a latência de chamadas adicionais.

Essas referências orientam o desenho. Os resultados observados acima vêm do código e das provas locais da Lívia.
