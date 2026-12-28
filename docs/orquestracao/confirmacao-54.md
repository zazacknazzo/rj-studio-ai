# Confirmação de uma escolha já entregue · #54

> **[D60 · Homologação independente C reprovada](avaliacao-c-54.md).** 28/12. [PR #66](https://github.com/zazacknazzo/rj-studio-ai/pull/66) congelado em `69b7c65`. Três de seis objetivos dirigidos cumpridos. Na avaliação independente, quatro de doze cumpriram o objetivo, cinco passaram com os dois leitores e três passaram em tudo. Sete reservas, um cancelamento, 27 respostas em 32 turnos realizados. Cinco retenções, quatro delas na verificação de horários. Priorizar referências verificáveis de horário, recuperação sem escrita indevida, escopo das mudanças e atendimento de dúvidas pela equipe. R21, R22 e C encerradas. Desenvolvimento da #60 em 749/750, 33 chamadas independentes remanescentes, sem ordem ativa. Usar novos casos e exigir outra homologação após correções. Sem merge, WhatsApp ou produção. Salon Soft continua oficial.

## D59 · Atendimento depois da avaliação independente

28/12/2026. O titular pediu corrigir as falhas mantendo liberdade de interpretação e redação. [PR #66](https://github.com/zazacknazzo/rj-studio-ai/pull/66) em rascunho sobre o #65. A reprovação da [D58](avaliacao-b-54.md) continua válida. Usar somente casos inéditos de desenvolvimento. A e B encerradas. O titular autorizou uma rodada R19 de até 64 chamadas, quatro do saldo e até 60 adicionais. Teto acumulado de desenvolvimento da #60 passa de 660 para 720. Reserva adicional máxima de R$ 6,266880, até R$ 6,684672 na rodada. Manter a tentativa 329 integralmente reservada. Validade original até 31/12 em São Paulo. As 129 chamadas da avaliação independente ficam separadas e sem ordem ativa.

### Decisões de produto

[Primeira revisão](https://github.com/zazacknazzo/rj-studio-ai/commit/65fcaf8c85ae51e39e2dedc4904777054e12ac1e) e [revisão das horas visíveis](https://github.com/zazacknazzo/rj-studio-ai/commit/b643deadf85d94eef5738f8e94545bb5548481a8).

- Ao consultar horários, o primeiro Luna escreve a resposta e pode fornecer uma alternativa breve na mesma geração. Se a primeira falhar na conferência de horário ou de escopo, a Agenda tenta preencher os horários na alternativa do autor, mantendo exatamente os identificadores escolhidos. A revisão recebe somente a proposta selecionada e preenchida. Exigir prova na consulta atual. Um veto continua impedindo a entrega. Isso não repete uma operação nem gera uma chamada extra.
- A conferência considera a mensagem montada. O texto adjacente ao horário pode mudar os minutos exibidos ou a última etapa. O calendário informa aos dois Lunas o dia da semana de cada data. Uma palavra ordinal pode designar uma etapa. O modelo avalia o contexto. A recepção deve tratar o prazo da cliente sem anunciar o fim da visita por iniciativa própria e explicar o que ficou pendente quando uma vaga deixa de existir.
- Na oferta de uma nova vaga, a Agenda também registra quais visitas da titular eram compatíveis, com versão, serviços, equipe e intervalos. Os Lunas distinguem outra reserva de uma troca explícita. Na troca, validar a versão escolhida, a origem e o destino e preservar o vínculo da visita no comprovante. Ofertas anteriores sem essa informação exigem nova busca para transferir. Uma mudança de opções durante a revisão pode exigir nova consulta.
- A titular identificada pode dar uma ordem explícita de cancelamento da visita inteira na mensagem atual. A iniciativa dispensa uma pergunta adicional quando os dois Lunas identificam separadamente o mesmo alvo, citam a ordem e sua identificação e os dados que ambos citam também identificam a mesma visita de forma única. O revisor recebe a operação sem a seleção do autor. A Agenda confere a titular, a mensagem integral, a unicidade, a versão e o comprovante. A existência de uma única visita é insuficiente. Uma dúvida ou divergência não autoriza cancelar. Conservar o caminho de consulta e aceite separado.
- Orçamento por extenso sem unidade pode comprovar o limite. A interpretação de quem paga e a origem do limite cabem aos modelos. A aplicação confere o número, os preços e a diferença. Contagens como um, dois ou três isolados continuam ambíguas.

### Validação com os dois GPT-6 Luna

O ambiente temporário usa o catálogo fictício do piloto. Eventos assinados, Worker local, PostgreSQL 17 com vector 0.8.2, painéis autenticados, saída capturada no simulador. Cada caso começa sem dados de clientes reais. Esforço baixo, serviço padrão, armazenamento desativado no provedor. Conferência da origem de cada resposta, estado da visita, titular, itens, CRM, recibos e registro de uso. O primeiro preparo foi interrompido antes de qualquer chamada porque faltava a referência local ao arquivo da credencial de teste. Conferidos o diário intacto em 656 e a ausência de geração antes de acertar a referência. Sem nova tentativa de chamada.

**R19 em b643dea.** 100 testes novos e 15 verificações do canal sem pulos. Sete conversas novas, 14 dos 16 turnos realizados, 12 respostas. Três reservas conferidas. Mediana de 10,08 s nos turnos executados. Duas comparações de orçamento corretas, inclusive com preços de outra pessoa. Prazo atendido sem antecipar a saída, confirmação em duas mensagens sem repetir a pergunta e preservação da reserva quando a cliente fez uma pergunta hipotética. Na disputa de vaga a alternativa passou, mas faltou dizer claramente que a reserva não tinha sido feita. Duas respostas retidas interromperam os respectivos casos. Não houve troca de data. O cancelamento explícito recebeu outra pergunta. 48 chamadas medidas, 14 leituras, dez continuações ou reformulações e 24 auditorias. R$ 5,013504 reservados e R$ 0,307584 estimados.

[Correção posterior à R19](https://github.com/zazacknazzo/rj-studio-ai/commit/3d22d0647de46483b3deebd27b6dc7ff229e2998). O revisor tinha interpretado a possibilidade de transferir como requisito da vaga. Agora essa referência fica guardada até a leitura da escolha posterior. Uma alternativa com duas marcações de horário não pôde ser montada. Agora o autor escolhe início ou etapas e redige os trechos antes e depois dos horários. A aplicação garante uma única inserção dos dados verificados. Pedir ao autor que preserve a informação de uma vaga perdida nas duas versões. No cancelamento as duas leituras indicaram a mesma visita, porém a grafia numérica da hora e o preenchimento dos serviços diferiram. Normalizar a representação da hora no campo estruturado. Exigir que cada leitura e os dados em comum apontem separadamente para o mesmo alvo. Revalidar os dados comuns dentro da transação.

**R20 em 3d22d06.** Autorização separada para até as 16 chamadas restantes, com reserva de até R$ 1,671168. Sem ampliação de teto. Preparar duas visitas fictícias por eventos assinados com respostas simuladas e conferir as visitas antes de passar a conversa aos modelos. Três cenários inéditos, quatro turnos reais, três saídas. A consulta seguida da troca funcionou e preservou titular, serviços, preço, identificador da visita e recibo. A consulta abriu também dois interesses desnecessários no CRM. O cancelamento recebeu outra pergunta. O detalhamento ficou retido. Mediana de 10,82 s. Foram 14 chamadas medidas, quatro leituras, três continuações e sete auditorias. R$ 1,462272 reservados e R$ 0,099516 estimados.

**Total desta intervenção.** 62 chamadas de desenvolvimento, 233.067 tokens de entrada e 17.971 de saída. R$ 6,475776 de reserva técnica e R$ 0,407100 estimados, sem equivalência a fatura. Diário de desenvolvimento da #60 em 718/720, R$ 74,993664 de reserva acumulada, R$ 4,723572 estimados para as tentativas com uso informado. R19 e R20 encerradas. Duas chamadas livres sem ordem de execução. Preservar a tentativa 329 sem medição.

### Versão após a R20

[Correção das etapas e dos interesses](https://github.com/zazacknazzo/rj-studio-ai/commit/37933215b1e8c171db4d670f03e7d69dba7480f3). Na alternativa estruturada de uma única visita, a chegada pode introduzir a sequência que começa no mesmo minuto. Verificar novamente o texto montado. Uma consulta explícita sobre uma oferta transferível da mesma titular não gera oportunidades extras pelos serviços já marcados. Preservar procura adicional declarada, outras oportunidades e tarefas de retorno. Uma pesquisa sem classificação comercial explícita conserva o comportamento anterior. Não houve limpeza retroativa.

Uma citação da ordem de cancelamento pode conter a identificação da visita, desde que haja teor próprio além do identificador. Na primeira reprodução sem provedor ainda houve outra pergunta. O autor havia citado a apresentação histórica da titular como única referência geral. [Correção da identidade](https://github.com/zazacknazzo/rj-studio-ai/commit/69b7c655d2469095d59c66eb1906d05e678e39b1). Exigir que a apresentação tenha sido feita pela titular, seja recente, tenha fonte e revisão independente e corresponda ao vínculo atual sob bloqueio. A autorização continua sendo a mensagem atual inteira, com as duas citações e a confirmação do auditor. Testes de identidade diferente ou vencida, falta de consentimento, veto e falta de fonte impediram escrita.

**Prova local em 69b7c65.** Árvore `6d14a1a655c5d3103fb8291dbf1394d27e1ee2d1`. Reproduzidos os quatro turnos da R20 em banco descartável, sem chamada ao provedor. Foram reutilizadas somente saídas estruturadas até a divergência, ajustando identificadores temporários. A transação de cancelamento usou as duas leituras capturadas. A confirmação após o novo recibo e seu parecer foram simulados. No detalhamento, a resposta do autor passou a ser montada com as duas horas corretas antes da revisão. O parecer sobre a nova redação foi simulado. O primeiro veto à mensagem incompleta continua válido. Na troca, os dois serviços ficaram ligados à mesma visita, sem mais duas oportunidades. O teste de reentrega não duplicou efeitos.

**Verificações da revisão final.** A seleção local de Luna, Agenda e CRM em modo sem banco teve 1.447 aprovações e 353 pulos. Em PostgreSQL local descartável passaram 176 testes sem pulos, incluindo 146 novos, os dois desfechos da disputa de vaga e a recuperação após interrupções. Análise estática e formatação passaram. [CI do piloto](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52395788863) com 1.902 testes de Agenda e conversas em PostgreSQL sem pulos, 4.063 aprovações e 115 pulos no trabalho offline, 20 testes do Worker. [Pacote Linux](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52395788651) aprovado. Não somar seleções sobrepostas.

### Limites

A revisão final não foi executada em uma nova bateria com os dois Lunas reais. Antes de repetir a homologação, validar em novos cenários de desenvolvimento o cancelamento sem pergunta redundante, a oferta por etapas, a remarcação com verificação do CRM e a clareza ao perder uma vaga. Nova rodada exige ordem específica. Uma nova avaliação independente precisa de outra amostra inédita, critérios definidos antes do congelamento e autorização própria. Não reutilizar as amostras encerradas.

Uma conferência de valores e agenda não garante a compreensão de toda frase. Os dois pareceres são do mesmo modelo e podem compartilhar erros. Avaliar tanto a fluidez quanto a proteção contra uma mudança de plano na próxima amostra independente. D38 em vigor. Sem merge, instalação, envio real, abertura do canal pessoal ou produção. Salon Soft continua oficial.

> **[D58 · Resultado da avaliação independente](avaliacao-b-54.md).** 28/12. [PR #66](https://github.com/zazacknazzo/rj-studio-ai/pull/66) em `b7e7070`. CI verde, 1.756 testes de Agenda e conversas em PostgreSQL sem pulos. Homologação reprovada. Sete de doze jornadas cumpriram os objetivos operacionais e seis tiveram consenso. Quatro respostas retidas e uma troca de data não concluída. B encerrada, 108 chamadas medidas, 129 remanescentes sem ordem ativa. Usar casos inéditos para recuperar o atendimento e preservar as proteções. Sem merge, WhatsApp ou produção.

## D57 · Reconfirmação de uma visita com várias etapas

28/12/2026. O titular pediu resolver as reconfirmações mantendo a liberdade dos Lunas e autorizou as chamadas necessárias para esta correção. Ordens de desenvolvimento separadas na #60, quatro conversas fictícias por rodada, até 40 chamadas e R$ 4,177920 por ordem. Depender da correção prévia para outra rodada. Contar desde a última chamada efetiva. Preservar a reserva integral da tentativa 329 e a validade original até 31/12 em São Paulo. Sem canal pessoal, clientes reais, amostra B ou uso das 237 chamadas independentes.

[Primeira revisão](https://github.com/zazacknazzo/rj-studio-ai/commit/0bfe4ef21edd62c8121aebe206e06c99f2eae5e8) e [restrição a reservas e remarcações](https://github.com/zazacknazzo/rj-studio-ai/commit/2a07bd880a2eb89435b7264c2c3f3a4cc8c31a85). Conferir a proposta entregue, a visita e as mensagens sem resposta. [R13](https://github.com/zazacknazzo/rj-studio-ai/commit/e8b73cb62473aa5df3b4a412da59c3321c08fb89) com 34 chamadas medidas (437–470), R$ 3,551232 reservados e R$ 0,211908 estimados. A restrição de escopo manteve idênticas as 34 entradas dos modelos. Duas mudanças de condição respeitadas. Uma oferta correta ficou retida pela validação do texto de saída. Na outra reserva o autor entendeu a reafirmação como dúvida e a reformulação também ficou retida. Nenhuma reserva criada.

[Segunda revisão](https://github.com/zazacknazzo/rj-studio-ai/commit/2c72bb8e3b7490094697019b5509c3dc7d73bf18). Autor avalia a proposta antes de separar eventos por serviço. A validação dos horários admite conectivos de tempo e dois serviços separados por pontuação com rótulos em lados distintos dos relógios. Conferir os horários, a ordem e os rótulos no texto de saída. Não classificar a intenção pelo texto de entrada. [R14](https://github.com/zazacknazzo/rj-studio-ai/commit/85565873cc7263114470511f86061cc14170889d) com 40 chamadas medidas (471–510), R$ 4,177920 reservados e R$ 0,257988 estimados. Autor decidiu reservar nos dois aceites e consultar nos dois pedidos alterados. O revisor vetou as duas reservas por atribuir a hora de chegada a cada etapa. Um aceite ficou sem resposta e o outro gerou nova pergunta. Nenhuma visita ou aprovação indevida.

[Terceira revisão](https://github.com/zazacknazzo/rj-studio-ai/commit/6c4f93f1bdd3d2ed366fcb8e0a7ed48714801412). Antes da avaliação por mensagem, o revisor interpreta o pedido original, identifica o alcance do horário e avalia a autorização para a visita. Não recebe a classificação do autor. A nova leitura pode impedir uma gravação. Nunca substitui a oferta entregue, a identificação, o consentimento atual, o voto por mensagem, a auditoria ou o comprovante. Sem frases fixas ou chamada adicional ao modelo.

[R15](https://github.com/zazacknazzo/rj-studio-ai/commit/2f797ead848d39a75a44bd2810b27bb2cd314410) com 32 chamadas medidas (511–542), R$ 3,342336 reservados e R$ 0,193644 estimados. A reafirmação em algarismos levou a uma única reserva. A condição de início conjunto impediu a gravação. O autor ainda interpretou a hora por extenso como mudança e a resposta foi retida. A outra consulta ficou sem oferta. Em ambas um marcador final redundante coexistia com horas corretas.

[Quarta revisão](https://github.com/zazacknazzo/rj-studio-ai/commit/005db551aa6e08526c11afea00670ba54fbaec50). Autor e revisor produzem avaliações independentes com a referência temporal e o trecho que introduz eventual alteração. Conferir a hora por extenso pelo valor. A aplicação só elimina um marcador solto no fim de frase completa com horário explícito e uma opção. Revalida o texto antes da auditoria. Contraprovas de serviço, variante, ordem, hora, data e marcador incorreto. As duas respostas retidas da R15 passaram na reprodução local da verificação dos horários. Isso isoladamente não prova compreensão da conversa.

[R16](https://github.com/zazacknazzo/rj-studio-ai/commit/d0b9d431396d686412bd7b0306044f33a15a426a) com 40 chamadas medidas (543–582), R$ 4,177920 reservados e R$ 0,246984 estimados. Nos dois aceites, um revisor e um autor ainda trataram a chegada como mudança. Uma resposta ficou retida e a outra insistiu na pergunta. As duas condições novas foram respeitadas, mas uma explicação de busca vazia ficou retida como se retomasse uma oferta. Nenhuma reserva.

[Quinta revisão](https://github.com/zazacknazzo/rj-studio-ai/commit/2641327b9e43ad43db017a67c870807eb4d8e461). Para uma única opção com várias etapas, projetar nos dados da Agenda o início do conjunto e os IDs dos serviços incluídos. Preservar integralmente a oferta original, os horários, os dois julgamentos e as garantias de autorização. Exemplo de interpretação de uma sequência e de mudança explícita, sem fornecer modelo de fala. Distinguir oferta de relato de busca vazia. A Agenda continua sendo a fonte de disponibilidade, vínculo e comprovante.

[R17](https://github.com/zazacknazzo/rj-studio-ai/commit/609f3534af4417c1ec2171913e9c80776ef773b0) com 38 chamadas medidas (583–620), R$ 3,969024 reservados e R$ 0,250956 estimados. T12 com o horário por extenso concluída, controles T13 e T14 corretos. T11 sem reserva e sem resposta. O autor ainda interpretou a reafirmação numérica como alteração do combinado.

[Sexta revisão](https://github.com/zazacknazzo/rj-studio-ai/commit/1a1fc8db9c51208a96602891124700b7760f23e9). Para uma proposta única de reserva ou remarcação em várias etapas, ler as entradas consecutivas como uma única resposta à oferta. Identificar os trechos por suas chaves originais e preservar as mensagens separadas no histórico, na checagem de autorização e no voto independente. Vedar avaliações novas sem a outra parte do par. Testes com correção final, mensagens repetidas, fonte inválida, mudança declarada e voto ausente.

O [primeiro pré-teste](https://github.com/zazacknazzo/rj-studio-ai/commit/5b6a40ecda1c50b7344d072bf9dc47e1c8d97eee) encontrou cinco falhas com nome pendente antes de iniciar a R18. Zero chamadas. [Versão final](https://github.com/zazacknazzo/rj-studio-ai/commit/16ba00909ef05d7d7ea3888142387053f4ea345c). Agrupar somente quando a cliente já está identificada. O ajuste preserva a origem de cada declaração. Passaram 1.249 testes locais de conversa, Agenda e CRM (346 dependentes de ambiente pulados), Ruff, 226 testes do laboratório e associados, 15 verificações com PostgreSQL e canal assinado, além da simulação sem custo. Conjuntos com sobreposição.

[R18](https://github.com/zazacknazzo/rj-studio-ai/commit/015ff19c4e8ff219e89b050452aa3098d684d28f) com ordem substituta no mesmo intervalo (621–660). 36 chamadas medidas, R$ 3,760128 reservados e R$ 0,235296 estimados. 12 leituras, 6 continuações e 18 auditorias. Dois GPT-6 Luna reais, canal simulado. Os dois aceites de serviços em sequência, um em algarismos e um por extenso, produziram uma visita cada sem nova pergunta. Cada revisor confirmou a referência à visita e as duas entradas. Um único comprovante por reserva, duas etapas nos horários corretos, CRM e Agenda consistentes. A condição de início simultâneo e o pedido de só consultar mais tarde foram respeitados sem gravar. Conferidos vínculos das oito respostas, quatro interrupções e reentregas sem duplicação. Nenhuma tarefa humana.

Fechamento da #60 nesta tarefa. R13 a R18 encerradas com 220 chamadas, R$ 22,978560 reservados e R$ 1,396776 estimados. Acumulado de 656/660 chamadas de desenvolvimento, R$ 68,517888 reservados, R$ 4,316472 estimados nas medições e uma retenção histórica sem medição. Sem ordem ativa para as quatro posições restantes. A amostra B permanece lacrada. As quatro conversas finais são evidência de desenvolvimento e não medem a frequência de erro em novas formulações. [PR #66](https://github.com/zazacknazzo/rj-studio-ai/pull/66) em rascunho, [Agenda Linux](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52367440006) aprovada. Conferir [CI completa](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52367439991), revisão independente e homologação antes de qualquer ativação. Produção suspensa, Salon Soft oficial.

## D56 · Reserva e cancelamento com os dois Lunas

28/12/2026. A pedido do titular, manter a liberdade dos dois Lunas, corrigir os três problemas da D55 e validar com novas conversas fictícias. Ordem do titular no chat para acrescentar até 40 chamadas de desenvolvimento e R$ 4,177920 de reserva, chegando a 440 e R$ 45,957120 até 31/12 em São Paulo. Saldo total autorizado nesta tarefa de 44, contando as quatro anteriores. R10 limitada a 26. R11 condicionada a falha nova e correção prévia, dentro do mesmo teto. As ordens privadas usam o saldo cumulativo da #60 e mantêm a retenção integral da tentativa 329.

[Revisão inicial 952b12e](https://github.com/zazacknazzo/rj-studio-ai/commit/952b12e6958486dfd61554ee5d394b91a27f3eb5). O revisor informa a origem e cada mensagem em campos obrigatórios para a identidade já declarada. A aplicação confere as evidências, sem inventar referências, relaxar o consentimento ou decidir pelo texto da cliente. A projeção dos eventos de desistência exclui os serviços da visita versionada em cancelamento. Decisões independentes sobre outros interesses e o bloqueio de contato conservam a própria análise. Uma pergunta sobre uma visita pode descrever os horários de todas as etapas, em ordem e com os rótulos correspondentes. Sem roteiros de resposta. Na comparação com entradas assinadas passaram o caso da R08 com voto estruturado, a proteção ao voto incompleto, a pergunta da R09 e a recusa de horário errado.

[R10](https://github.com/zazacknazzo/rj-studio-ai/commit/9482584f4586987b1f337f9bf8d67d97a50db069). 140 testes locais, 15 controles assinados e transporte simulado passaram. Houve 16 chamadas medidas, 5 leituras, 3 continuações e 8 auditorias. R$ 1,671168 de reserva e R$ 0,107280 estimados. Resultado parcial de atendimento. Na T07, após a preparação fictícia, houve pergunta auditada com os dois serviços e os horários corretos em 11,77 s. Após o aceite a resposta de cancelamento chegou em 6,38 s. A mesma visita ficou confirmada até o aceite, depois cancelada na versão 2, com comprovante e as duas oportunidades atualizadas. Na T11 a opção foi oferecida. Após a interrupção o autor quis esclarecer a ordem dos serviços e a revisão não liberou a fala. O vínculo de uma oferta anterior rejeitou os dois inícios corretos. Nenhuma reserva ou envio indevido.

[Correção 5afe867](https://github.com/zazacknazzo/rj-studio-ai/commit/5afe867aaddf33175c0694273cf72d40ff29b79c) após a falha da R10. O esclarecimento de uma única opção já entregue aceita a sequência comprovada, sem ativar escrita nem relaxar as regras de uma nova oferta ou cotação parcial. Orientação contextual para distinguir reforço de aceite e mudança do pedido sem decidir por palavras-chave. Com entradas assinadas, a explicação real antes recusada passou e a mesma explicação com uma hora alterada ficou retida. Offline na versão final, 1.187 testes aprovados e 346 pulados. R11 autorizada pelo gatilho anterior, limitada às 28 chamadas restantes (413 a 440), com máximo de R$ 2,924544 reservados. Nenhum acesso à avaliação independente, instalação ou ativação do WhatsApp.

[R11](https://github.com/zazacknazzo/rj-studio-ai/commit/dcadf7154f5d16a7cc9795e7971254a45db5f4fb). 141 testes locais, 15 controles assinados e ensaio de transporte aprovados. Duas clientes distintas. As consultas encontraram a opção solicitada, mas a conferência da primeira oferta ainda recusou a informação dos dois inícios, antes de qualquer aceite. Nenhuma visita criada e nenhum envio. Oito chamadas medidas, R$ 0,835584 reservados e R$ 0,043416 estimados. Junto com a R10 foram usadas 24 chamadas. Os dois testes foram encerrados. O titular autorizou a R12 por nova ordem apenas com as 20 chamadas restantes (421–440), R$ 2,088960 de reserva, sem ampliar o teto.

[Revisão 9687111](https://github.com/zazacknazzo/rj-studio-ai/commit/96871112c194aa248e00a5ec6cd81ecbea13e529). Na primeira oferta uma única composição completa pode informar os inícios de todas as etapas, vinculados à consulta, sem substituir a prova da ordem ou a revisão factual. Protegida a fronteira entre abreviação e qualificação de outro serviço. Conservador para sinônimos e ligações pouco usuais. Em caso de desistência proposta dentro do cancelamento, um retorno independente solicitado para o mesmo serviço fica em conferência, preservada a oportunidade. A recusa explícita de contato continua prioritária.

1.199 testes locais de conversa, Agenda e CRM aprovados, 346 pulados em modo offline. Dez verificações adicionais com banco e canal de teste, incluindo as duas ofertas retidas na R11, a explicação da R10 e contraprovas com horários errados e evidência ausente. O cancelamento com os Lunas reais foi observado na R10. A revisão final também passou com as saídas gravadas desse caso em banco novo, incluindo repetição de eventos, pergunta antes de cancelar, aceite, recibo, Agenda e projeção no CRM. Sem nova geração de cancelamento na R12.

[R12](https://github.com/zazacknazzo/rj-studio-ai/commit/2d8c80f71da2c992c3fc32916f36ef347d94298b). 142 testes do laboratório, 15 controles assinados e transporte simulado passaram. Dezesseis chamadas medidas, seis leituras, duas continuações e oito auditorias. R$ 1,671168 reservados e R$ 0,102864 estimados. As quatro respostas foram aceitas no canal simulado e vinculadas à entrada e destinatário corretos. Conferidos eventos repetidos, as duas interrupções, comprovante, cliente e serviços.

T11 concluída. Em 10,21 s a opção foi ofertada e em 12,34 s as confirmações seguidas produziram uma só reserva com as duas etapas. A revisão emitiu as citações estruturadas da origem e das duas mensagens, com verificação positiva de titularidade. T12 respondeu em 9,87 s à busca e em 17,17 s à sequência. O texto detalhou os dois inícios corretos. O autor interpretou a reafirmação da hora de chegada como possível pedido de início simultâneo e perguntou se podia agendar em sequência. Restou uma reserva em aberto, sem silêncio ou confirmação falsa. Aprofundar essa distinção sem presumir intenção. Na 11ª verificação local adicional, a pergunta manteve a opção e um aceite explícito simulado repetido gerou uma única visita. Não contar essa extensão como reserva real dos modelos.

Fechamento da #60. As três ordens somaram 40/44 chamadas medidas, R$ 4,177920 reservados e R$ 0,253560 estimados. Total acumulado 436/440, R$ 45,539328 reservados e R$ 2,919696 estimados nas chamadas medidas, uma tentativa anterior sem medição com reserva integral mantida. Quatro chamadas sem ordem ativa. Rodadas encerradas, não repetir. B lacrada e 237 chamadas independentes intactas. Produção suspensa, Salon Soft oficial, canal pessoal fechado. [PR #66](https://github.com/zazacknazzo/rj-studio-ai/pull/66) em rascunho. [Agenda Linux](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52357022701) aprovada. Conferir o término da [CI completa](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52357022664), a revisão de código e a homologação antes de qualquer ativação.

## D55 · Validação com os dois Lunas

28/12/2026. Mesma árvore de produto do [PR #66 em 2a0b5cc](https://github.com/zazacknazzo/rj-studio-ai/commit/2a0b5ccd02b69110fb39c4de88700372c8679f25). Os dois laboratórios foram autorizados separadamente no chat, dentro do saldo de desenvolvimento da #60, com dados fictícios, PostgreSQL descartável, canal assinado e transporte de saída simulado. Nenhuma alteração de produto ou da instalação pessoal.

[R08](https://github.com/zazacknazzo/rj-studio-ai/commit/8b1fbcd2ae9d47a0fb446b478515ce5c3b4833ca) autorizada até 18 chamadas, R$ 1,880064 de reserva. Passaram 138 testes, 15 controles assinados e o ensaio de transporte. Houve 10 chamadas medidas, 3 leituras, 2 continuações e 5 auditorias. Reserva de R$ 1,044480 e estimativa de R$ 0,073212. Captura encerrada, atendimento reprovado.

A busca por dois serviços usou os códigos completos do catálogo e mostrou somente o início solicitado, 14h, com composição e horário corretos. Demorou 9,53 s. Em seguida duas confirmações interromperam a leitura inicial. Conferidos o vínculo de interrupção, uma única resposta aceita ao primeiro pedido, zero visita, zero comprovante e dois interesses no CRM. Após 18,08 s a confirmação foi para revisão sem resposta. O cancelamento não chegou a iniciar na R08.

Causa reproduzida offline. Na revisão de identidade, o auditor selecionou a origem anterior e classificou as duas mensagens como da mesma titular, mas omitiu a última de `references`. A verificação `_verified_echo` barrou a escrita. A tentativa seguinte alegou indevidamente falha na validação da titularidade e foi vetada. Em duas contraprovas com entradas assinadas, banco local e saídas de modelos congeladas, o registro original reproduziu a revisão sem reserva. Mudando apenas a referência ausente no voto simulado, a mesma oferta gerou uma única visita e comprovante. Identificadores efêmeros ajustados à base de teste. É uma contraprova causal, não uma autorização para preencher referências ou liberar o agendamento no produto.

[R09](https://github.com/zazacknazzo/rj-studio-ai/commit/0d0eec017c59611b6b1cb7a8d25958b549997001) autorizada uma vez para cancelar uma visita fictícia prévia, até oito chamadas e R$ 0,835584. Passaram 139 testes, 15 controles assinados e o ensaio de transporte. No preparo local, telefone coincidente sem vínculo explícito não possibilitou localizar a visita. A preparação final criou a reserva pelo fluxo assinado com respostas programadas, conferindo titular, conversa, Agenda e duas oportunidades. As oito inferências simuladas e duas saídas capturadas desse preparo foram excluídas da contagem real.

R09 encerrada com captura parcial. Quatro chamadas medidas, uma leitura, uma continuação e duas auditorias. R$ 0,417792 de reserva e R$ 0,029784 de estimativa. Após 12 s, zero resposta para o cancelamento. O auditor aprovou a pergunta de confirmação, mas divergiu em duas avaliações de desistência comercial, primeiro `end_interest` e depois `selection_only`. O CRM e a Agenda mantiveram os dois serviços, a mesma visita confirmada na versão 1 e só o comprovante de reserva. O laboratório interrompeu o caso por falta de resposta aprovada. Nenhum aceite simulado após o silêncio. O indicador de vínculo ausente deriva da falta de saída, sem evidência de entrega a destinatário errado.

Três contraprovas com o canal simulado. A original repetiu `decision_unverified`. Retirar os eventos de desistência e os votos correspondentes revelou uma segunda recusa em `slot_proof.py`. A pergunta indicava os inícios corretos dos dois serviços, mas o verificador só aceitou a hora inicial. Omitir também o início do segundo serviço liberou a pergunta. Em todas as variantes a visita foi preservada. Nenhuma inferência paga nas cinco contraprovas das duas rodadas.

Reconciliação da #60. Mais 14 chamadas medidas, R$ 1,462272 reservados e R$ 0,102996 estimados. Acumulado 396/400, R$ 41,361408 reservados e R$ 2,666136 estimados nos consumos medidos, além da reserva integral mantida para a chamada 329 sem medição. Restam quatro chamadas de desenvolvimento sem ordem ativa. Não repetir R08 ou R09. Amostra B fechada e 237 chamadas independentes intactas.

**Atendimento reprovado para produção.** Próximo trabalho recomendado. Corrigir a citação de evidências na auditoria de identidade sem inventar referências, separar a solicitação de cancelamento da desistência comercial e rever o tratamento de horários por etapa sem autorizar horários incorretos. Manter a exigência de aceite e comprovante. Repetir as contraprovas após corrigir o código e só então novas jornadas sob nova ordem. WhatsApp fechado e Salon Soft oficial.

## D55 · Validação das correções

28/12/2026. O titular pediu validar as correções. A árvore local `05a6360` coincide com a da revisão [2a0b5cc do PR #66](https://github.com/zazacknazzo/rj-studio-ai/commit/2a0b5ccd02b69110fb39c4de88700372c8679f25). Nenhuma mudança no produto. Esta etapa mede o comportamento do software com registros anteriores e respostas controladas.

Com as leituras originais e a Agenda congelada da R07, T01, T02 e T08 voltaram a oferecer respectivamente hidratação às 16h, luzes e corte às 14h, 14h15 e 14h30 e pedicure às 16h. A busca direta com o código de publicação ainda reproduz o erro anterior. A resolução no caminho atual da conversa recuperou os serviços e intervalos corretos. Na T07 foi barrada a alegação de cancelamento sem comprovante. A pergunta vinculada ao pedido certo passou. Ação, horário ou referência incompatíveis e aprovação genérica não passaram. Essas verificações não repetem a geração dos Lunas.

Passaram 245 casos selecionados do projeto e três jornadas complementares locais, 248 sem saltos. Entre os selecionados estão o atendimento, catálogo, agenda compartilhada, disputa da vaga, nome, limite de preço, autorização e proteção da resposta desatualizada. No navegador em 1440 e 390 px, abrir a visita, remarcar e cancelar durante a digitação conservou o rascunho, avisou sobre a visita cancelada e bloqueou o envio antigo.

As três jornadas adicionais cobriram pé e mão, luzes com corte e hidratação com escova. Usaram entradas assinadas, PostgreSQL, Worker e respostas programadas. Para cada jornada, cinco entradas distintas, uma interrompida pela segunda confirmação, quatro respostas capturadas e uma única visita com dois serviços. Reentregas não duplicaram o efeito. O pedido de cancelamento manteve a visita confirmada até o aceite explícito. Após o aceite, mesmo identificador na versão 2, comprovante, dois vínculos cancelados na ficha, sem próxima visita. Conferido após reinício em pausa.

Preparação local da R08 sem geração. Em separado, passaram 138 testes do laboratório, 15 controles assinados e o ensaio de transporte simulado. Não somar baterias. Na #60 continuam 382/400 chamadas utilizadas. A tentativa 329 continua reservada. Aguardando ordem separada para uma única jornada fictícia inédita com os dois Lunas, no máximo 18 chamadas de desenvolvimento e R$ 1,880064 de reserva. Verificar confirmação interrompida, busca, reserva, pergunta de cancelamento e resposta final com comprovante. Não ampliar o saldo nem repetir rodadas. Permanecem pendentes revisão de código e homologação. Amostra B lacrada, 237 chamadas independentes intactas, WhatsApp fechado, Salon Soft oficial, produção suspensa.

## Verificação final da D54

28/12/2026. [PR #66 na revisão 2a0b5cc](https://github.com/zazacknazzo/rj-studio-ai/commit/2a0b5ccd02b69110fb39c4de88700372c8679f25) em rascunho. Conferida a igualdade da árvore local e da remota. A revisão 92b6ab2 passou em 222 casos locais selecionados. Na CI dessa revisão, 1.598 passaram e um teste ainda usava o voto antigo para a pergunta de cancelamento. Reproduzido localmente. A revisão seguinte só acrescenta o voto independente da pergunta ao caso simulado e verifica que a visita permanece ativa antes do aceite. O caso e as 13 contraprovas locais passaram. Código do produto inalterado desde c45fba2.

Na revisão final passaram os quatro trabalhos. [Agenda Linux](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52218421268) e [verificações do piloto](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52218421221). Suíte com PostgreSQL de 1.599 testes sem pulos, suíte offline com 3.975 aprovados e 109 pulados, integração do Worker com 20 aprovados. Não somar baterias sobrepostas. Encerrado o banco local de ensaio. Nenhuma nova geração após a R07, instalação, virada ou comunicação com clientes. A aprovação técnica não homologa o atendimento. Manter próximos passos da D54 abaixo.

## D54 · Agenda integrada e segunda auditoria

27/12/2026. O titular pediu corrigir os problemas observados na R05, integrar a Agenda e realizar outra auditoria profunda antes de pôr a Lívia online. [PR #66](https://github.com/zazacknazzo/rj-studio-ai/pull/66) em rascunho sobre o #65, código [01ab022](https://github.com/zazacknazzo/rj-studio-ai/commit/01ab02265abe772737c657c23894c7554ec255bd) e complemento apenas documental [f6aad65](https://github.com/zazacknazzo/rj-studio-ai/blob/f6aad655ba7c11f68e7f6dc1ff4f86846234bbb7/docs/evidence/54/integrada-d54.md). Preservados D33, D37, D38 e D39. Sem merge, instalação, migração, abertura do canal ou produção. Salon Soft oficial. A última instalação pessoal continua na D53.

Titular confirmada por evidência anterior verificável e nova leitura independente durante a interrupção. Limite vigente da cliente separado do preço da alternativa cotada. A proposta auditada confere os inícios realmente oferecidos e a composição da vaga. Ainda há risco de interpretar mal uma expressão não coberta ou bloquear uma resposta correta. Nenhum roteamento por frase da cliente, terceira IA ou nova fila.

[Decisão da Agenda compartilhada](https://github.com/zazacknazzo/rj-studio-ai/blob/f6aad655ba7c11f68e7f6dc1ff4f86846234bbb7/docs/decisions/0054-agenda-compartilhada.md). Canal assinado de ensaio, PostgreSQL descartável, Worker local, respostas programadas e HTTP capturado. Três sessões em uma base interna, bloqueio às 14h, dois serviços às 15h, remarcação para 16h e 16h45, reinício, evento repetido, troca de operador e retirada de acesso. Disputa concorrente da vaga nas duas ordens, uma visita e um recibo por prova. Não confundir com união das instalações reais.

Segunda auditoria. Encontrada tentativa que ficava incerta e podia bloquear a retomada após a recepção mudar a visita ou ficha antes da submissão. Corrigido o encerramento atômico apenas para entrega obsoleta comprovadamente não iniciada. Repetidos cancelamento, reinício, resposta manual e proteção à tentativa iniciada. Reforçada a conferência de nome, orçamento, dia, hora e relato posterior. Aviso de cancelamento agora identifica a visita, conserva o rascunho e bloqueia envio obsoleto. Em verificações sobrepostas passaram 28 casos de banco e fila, quatro repetições de navegador, 36 casos de autenticação e integração e 55 verificações em Linux sem rede. Uma espera do navegador e uma troca de serviço falharam sob carga e passaram separadamente, sem causa demonstrada.

[R06](https://github.com/zazacknazzo/rj-studio-ai/commit/75a92fcd3204f37708d4684292c6e3bbb756c08c) autorizada uma vez na #60, desenvolvimento sintético, até 72 chamadas e R$ 7,53. Após 136 testes, 15 casos assinados e controle de transporte, a primeira requisição falhou por autenticação sem medição. Zero resposta ou escrita de visita. Preservar os R$ 0,104448 integrais da tentativa 329 e o registro original. Uma consulta de metadados confirmou HTTP 401 na credencial de teste usada. O titular forneceu nova credencial privada só para o laboratório, com acesso ao modelo verificado sem geração. Nenhuma troca de chave da instalação.

[R07](https://github.com/zazacknazzo/rj-studio-ai/commit/3e97ddede59040e7d1b7e11120d0f3d98b3ad263) autorizada em nova ordem apenas pelas 71 chamadas restantes, R$ 7,415808 de reserva, sete jornadas inéditas. 137 verificações locais. O controle confere a tentativa 329 no histórico antes de cada reserva e conserva o valor anterior. Sem consumo da avaliação independente. Não repetir as rodadas.

R07 capturada. As 15 contraprovas assinadas e o ensaio de transporte passaram. Em seguida, 53 chamadas medidas, 17 leituras, 10 continuações e 26 auditorias. Reserva R$ 5,535744 e custo estimado R$ 0,346164. As duas ordens juntas usaram 54 de 72 chamadas e R$ 5,640192 de reserva. Acumulado da #60 em 382/400, reserva de R$ 39,899136, estimativa dos consumos medidos de R$ 2,563140 mais uma tentativa sem medição com reserva retida. Restam 18 chamadas de desenvolvimento sem ordem de gasto. B fechada e 237 chamadas independentes intactas.

Em 17 turnos planejados, 16 executados, 13 respondidos, mediana de 8,66 s e máximo de 18,58 s nas respostas. Duas reservas com os dois respectivos recibos de visita e dois de cadastro, nenhum cancelamento. A leitura editorial dos diálogos sem acesso aos resultados técnicos considerou T03 e T05 resolvidos. T03, dois serviços na mesma visita. T05, novo limite respeitado e pausa sem insistência. T10, conflito com alternativas válidas sem reserva indevida, escolha em aberto. T01 deixou o próximo passo em aberto após a confirmação interrompida. T02 e T08 tiveram silêncio, sem prova da desistência em T08. Nas três primeiras consultas afetadas, o modelo usou uma chave de publicação válida que a Agenda não reconheceu. T07 reservou, mas não concluiu o cancelamento. A alegação sem recibo foi vetada e não houve resposta final.

[Correções após os Lunas reais](https://github.com/zazacknazzo/rj-studio-ai/blob/92b6ab2581200b17dd6f286720c1e41a56245437/docs/evidence/54/integrada-d54.md) em `92b6ab2`, código `c45fba2`. A resolução aceita chaves inequívocas do catálogo e distingue busca de opção entregue. Com dados congelados, as três consultas antes sem catálogo retornaram os horários esperados. Um teste assinado com confirmação interrompida falhou antes e passou depois da mudança. A preparação de cancelamento ou presença requer vínculo com a ação recém-proposta, horário compatível e revisão independente da pergunta. A primeira CI apontou dois bloqueios indevidos ao pedir o nome e uma confirmação programada por extenso. Corrigida a retomada sem repetir o horário e atualizado o exemplo para notação numérica. As três falhas foram reproduzidas e passaram localmente, assim como 93 casos de horário, catálogo e autorização. Não houve nova geração real após esses ajustes.

**Sem aprovação para produção.** Conferir a CI do último SHA e revisar as mudanças empilhadas. Antes da avaliação independente, obter ordem própria para novas conversas reais de desenvolvimento e conferir limite e validade. Verificar em especial cancelamento, correção de identificação, oferta parcial, interrupção e se o próximo passo ficou claro. Conferir teclado, zoom e fluxo no balcão com a equipe. Conciliar reservas futuras do Salon Soft e ensaiar a troca de base e a restauração separadamente. Não substituir a agenda oficial, reabrir o WhatsApp ou ligar reservas por iniciativa do executor.

## Encerramento da D53

27/12/2026. A janela pessoal do [PR #65](https://github.com/zazacknazzo/rj-studio-ai/pull/65) expirou às 19h49min30s de Brasília. Na conferência às 22h44, autoridade inativa, painel em pausa, nenhuma entrega incerta e nenhuma pendência. Zero chamadas, zero envios e zero reserva adicional registrados nessa janela. A conversa, a ficha e a visita de ensaio conferem com o estado anterior. Comprovante recolhido, túnel parado e painel local preservado. A D53 não acrescenta prova de conversa real na nova interface.

As quatro verificações da versão `770dab1` passaram. Continuam pendentes revisão e integração da candidata, avaliação independente do atendimento, teste no balcão com aparelho físico e implantação da Agenda autorizada pelo titular. A instalação de ensaio e a Agenda online são separadas. Comprovar a disputa da última vaga entre recepção e WhatsApp na mesma Agenda antes de habilitar reservas automáticas. A D37 permanece válida, com Salon Soft oficial. Nenhuma nova janela ou chamada de modelo autorizada nesta conferência.

## D53 · Teste pessoal da interface

27/12/2026. O titular solicitou atualizar e abrir a Lívia no Mac e reabrir o teste no próprio WhatsApp com os mesmos limites da D51. Autorização única para o painel da [D52 no PR #65, 770dab1](https://github.com/zazacknazzo/rj-studio-ai/pull/65), antes da homologação independente. Até 30 minutos, 40 chamadas de IA incluindo sugestões, 20 envios somados da Lívia e do operador, reserva bruta de 4.177.920 microreais e franquia de serviço sem custo adicional de WhatsApp. Sem extensão ou nova abertura implícita. Permanecem D33, D37, D38 e D39. Sem produção, merge, laboratório ou abertura de B.

As quatro verificações de CI do #65 passaram. Instalados código e painel da revisão no projeto privado existente em pausa. Worker e vínculos verificados sem republicação. Esquema já atualizado, conciliação dos dois lados confirmada. Mesma persona de ensaio, conversa, ficha e visita fictícias preservadas. Confirmados arquivos servidos, grade aberta no aplicativo nativo, controle de sessão, isolamento externo, rejeição de evento sem assinatura, 14 eventos sintéticos locais sem efeito nos contadores, titular único, coexistência, franquia e reserva.

Uma abertura confirmada no painel e na autoridade. Conversa inicialmente no automático, sem pendência. Respostas manuais e sugestões habilitadas dentro dos limites pessoais. Expiração em 27/12/2026 às 19h49min30s de Brasília ou antes pelos limites e controles do canal. O registro da abertura não prova resposta ou entrega posterior. Após expirar, conferir pausa, recibos e saldos, recolher o comprovante e parar o túnel após a conciliação. Não reabrir sem nova ordem.

## D52 · Interface da recepção

27/12/2026. O titular pediu aplicar a auditoria do turno e avaliar estados, memória, acabamento, responsividade, velocidade e primeiro acesso. [PR #65](https://github.com/zazacknazzo/rj-studio-ai/pull/65) em rascunho sobre o #64 em `d8ef666`. Revisão `770dab1`. [Matriz dos 21 achados e reprodução](https://github.com/zazacknazzo/rj-studio-ai/blob/770dab1ed0a8635655ff0b4c09c26fa109e7232e/docs/evidence/54/recepcao-d52.md).

Ações da pessoa anterior desaparecem ao filtrar. Sugestão editável e rascunho de resposta na sessão da aba por conversa, cliente e revisão. Revisar mudanças antes do envio. A perda de acesso limpa o contexto. Uma interrupção de rede suspende a confirmação de devolução. Formulários avisam antes de descartar. Mensagens e gravações não são repetidas automaticamente.

Edição conjunta da visita, comparação do que muda, conflito antecipado e proteção de revisão manual idêntica inclusive no servidor. Escolha explícita em telefone compartilhado. Urgências futuras visíveis, retorno para hoje e confirmação de resolução. Convite separado da recuperação. Guia opcional por perfil em Minha conta, exemplo fictício sem criar registros. Catálogo esclarece o efeito da publicação.

Listas em lotes, filtros locais, pré-carregamento do código da Agenda e reaproveitamento por revisão. Adiar virtualização até evidência de lentidão. Feedback imediato para seleções e preferências. Só declarar sucesso após a confirmação de operações com efeito externo ou persistente.

Passaram 17 casos de navegador em Chrome e WebKit, 16 de painel e canal com provedores simulados e 64 de domínio e persistência. O caso de restauração exigiu incluir os binários locais do PostgreSQL no caminho e passou na repetição. Incluídos novos ensaios de revogação durante edição, rascunho ao voltar da Agenda, sugestão, filtros, prazo e visita com dois serviços. Em simulação isolada também passaram desconexão com devolução aberta e teclado emulado. Ruff, empacotamento e Agenda Linux passaram.

Revisar o #65, conferir o estado das demais verificações do GitHub e testar teclado e áreas seguras em aparelhos reais e zoom nativo. A demonstração local usa dados fictícios e respostas programadas. Sem mudança na instalação pessoal, produção, WhatsApp, modelos ou saldos. D51 encerrada. D33, D37, D38 e D39 preservadas.

## Encerramento da D51 e auditoria de interface

27/12/2026. Prazo vencido. Conferidos autoridade inativa, pausa no painel, ausência de pendência de atendimento e de entrega incerta e recibos entregues no histórico. Sem destino fora da autorização. Túnel interrompido e comprovante pessoal recolhido. D37 e D38 mantidas. Sem nova ativação.

A pedido do titular, um agente fotografou o frontend do [PR #64 em d8ef666](https://github.com/zazacknazzo/rj-studio-ai/pull/64) e outro simulou o turno completo. A orquestração verificou acesso, permissões, concorrência e recuperação. Chromium e WebKit em larguras de computador e celular. Agenda, Clientes, Pendências e acessos em banco descartável. WhatsApp, e-mail e cenários da galeria simulados, sem tráfego comercial. A jornada com nota e dois serviços exigiu 13 interações de negócio, a remarcação válida seis e o cancelamento três. São caminhos medidos, sem pretensão de mínimo ou de teste com funcionárias do salão.

Duas falhas impedem recomendar a virada no estado atual. Ao filtrar outra cliente, a lista se atualiza e ações da pessoa anterior permanecem disponíveis no detalhe. O formulário de agendamento abriu para a ficha anterior. Comportamento também observado nas tarefas e conversas. Após conflito de remarcação, escolher a própria vaga original mostrou sucesso e gerou uma revisão sem mudança. Não houve acionamento de destinatário real.

O relatório privado soma 21 propostas e 136 capturas fictícias. Prioridades adicionais são detectar sobreposição antes da revisão e preservar o texto ao digitar na sugestão. Retestar com a equipe e telefone físico. Esta análise não altera o produto, a prioridade decidida pelo titular ou a autorização de implantação.

## D51 · ensaio pessoal pelo painel

27/12/2026. O titular autorizou atualizar a base fictícia, o painel e a autoridade privada e reabrir uma vez para seu próprio número. Exceção pessoal à D38 antes de terminar a homologação. Mesmos limites de até 30 minutos, 40 chamadas incluindo sugestões, R$ 4,18 de reserva máxima de IA e 20 envios compartilhados com o operador, sem custo adicional de WhatsApp. Sem renovação implícita. D37 mantida, sem produção, merge, laboratório ou abertura de B.

Instalado o [PR #64 em d8ef666](https://github.com/zazacknazzo/rj-studio-ai/pull/64) com as quatro [verificações de CI aprovadas](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52151191304). Em pausa, conferidos código, vínculos e estado da autoridade, migração e conciliação da base nos dois lados da manutenção. Conversa, entregas, ficha e visita preservadas. Os 14 eventos sintéticos locais em pausa não moveram os contadores. Conferidos aplicativo, canal, isolamento do painel, assinatura obrigatória, franquia e reserva.

Uma abertura confirmada com titular único, envio pelo painel habilitado para a sessão e conversa sob controle humano. O modo inicial foi `personal_waiting`. Só uma nova entrada da sessão abre o campo e permite a sugestão pessoal. Os controles globais de sugestão permanecem desligados. O operador decide se envia ou confirma a devolução de uma pergunta sem resposta. O titular avaliou a experiência como ótima durante o ensaio. Na conferência parcial, uma devolução foi processada e gerou uma única resposta entregue, vinculada à pergunta original, sem outra entrada entre as duas. A conversa voltou ao modo automático sem pendência. A conferência não distingue o uso da sugestão e o envio manual. Após expirar, conferir pausa, conciliação e pendências, recolher o comprovante e parar o túnel. A abertura registrada não é prova de atividade atual nem autorização para outra janela.

## Encerramento da D49 e revisão da D50

27/12/2026. A autoridade expirou no prazo e o painel formalizou a pausa no ciclo seguinte. Permissão da D49 retirada e túnel parado. O operador manteve a conversa assumida. Sem chamadas ou submissões nesta janela. Conferidos o histórico, os recibos, a ficha e a visita preservados. O painel continua em consulta na revisão anterior. Não devolver a conversa em nome do titular.

[PR #64 em d8ef666](https://github.com/zazacknazzo/rj-studio-ai/pull/64). A última mudança acrescenta prova da escolha recebida durante a pausa. A oferta anterior não autoriza marcar depois de assumir. A Lívia pode responder e reconferir a Agenda. Passaram os cinco testes de escolha, incluindo essa retomada. Também passaram 37 testes da autoridade, uma seleção de 40 no ensaio isolado e 8 casos focados com sobreposição. [CI](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52151191304) ainda em andamento, com Agenda Linux e Worker já aprovados. Sem manutenção ou ativação da D50. Aguardar autorização para o alvo e para os custos. A próxima sessão com envio manual precisa de entrada nova do titular e preserva a pausa da conversa.

## D50 · resposta na devolução

27/12/2026. Após o ensaio da D49, o titular pediu para voltar a ter sugestão no campo, enviar pelo painel e fazer a Lívia responder à última pergunta da cliente quando ainda pendente. [PR #64](https://github.com/zazacknazzo/rj-studio-ai/pull/64) sobre o #63. O painel pessoal e a autoridade externa antes recusavam o envio manual. A autorização passa a ser específica da sessão, com teto de envios compartilhado, titular único e nova entrada necessária. A D49 permanece exclusiva da revisão anterior. Esta decisão de produto não autoriza gasto, publicação, ativação ou produção.

Na conversa assumida, o rascunho tem cobrança própria, é auditado e não pode gravar dados, agendar ou enviar por si. Preservar saldo para uma resposta auditada na devolução. A confirmação identifica a última entrada de texto elegível da sessão. Uma resposta humana registrada, uma decisão automática já tentada, veto, revogação ou incerteza de entrega impedem o reprocessamento. A fila usa o mesmo ID de entrada e os dois Lunas. A devolução é gravada junto com o recibo e só permite a primeira tentativa. Se a equipe retomar antes de o processamento começar, outra devolução confirmada pode atender a pendência. A retomada da empresa nunca dispara atendimentos passados.

Provas locais na revisão `2ada572` com dados fictícios, Worker local e envio capturado. Atendimento em tela de celular, sugestão aceita ou editada, envio único, chegada de mensagem nova, devolução durante geração, reentrada antes da primeira tentativa, limites, migração em pausa e reversão da transação. A suíte direta do Mac exigiu repetir a seleção de áudio em Linux e G0 com a barreira de rede do repositório. As duas seleções passaram em Linux sem rede. Sem prova paga ou entrega no aparelho para D50. Conferir [CI](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52150576749), [passagem](https://github.com/zazacknazzo/rj-studio-ai/blob/2ada57267b66bac6160ef5c055c146684d619ef2/docs/handoffs/TICKET-54.md) e [procedimento](https://github.com/zazacknazzo/rj-studio-ai/blob/2ada57267b66bac6160ef5c055c146684d619ef2/docs/operations/canal54.md). Antes de atualizar o mesmo Worker e migrar a base de ensaio, verificar autorização específica, pausa, alvo, saldos e conciliação. Se a concessão ou entrega ficar incerta, parar e conferir recibos. Não reenviar.

## D49 · ensaio pessoal de devolução

27/12/2026. O titular pediu o ensaio do botão e autorizou uma única janela exclusiva antes da homologação, com limites de tempo, chamadas, respostas e reserva confirmados em privado. Exceção à D38 restrita ao [PR #63](https://github.com/zazacknazzo/rj-studio-ai/pull/63) na revisão `00d00ef`. A D37 permanece em vigor.

Conferidos titular único, franquia, saldo, coexistência, isolamento e integridade da conversa, ficha e visita fictícias. A pausa preservou contadores em 14 eventos sintéticos. Painel inacessível pelo túnel e webhook recusou o teste sem assinatura. Ao abrir, canal e painel ativos, modo pessoal automático e ação de assumir disponível, sem pendências. O ensaio de assumir e devolver no aparelho cabe ao titular. A devolução só habilita respostas às novas mensagens. Verificar em privado a situação corrente. Sem autorização para reabrir, ampliar, publicar ou ativar produção.

## Instalação pessoal da D48

27/12. A D47 expirou com cinco entregas conferidas, uma visita confirmada com dois serviços e os dois vínculos no CRM, nenhuma pendência ou destino fora da lista. Após a pausa, o operador encerrou a permissão e parou o túnel e o painel para trocar o pacote local. Conferiu conciliação antes e depois, manteve a mesma persona e comparou as mensagens, entregas, visitas, recibos, contatos e interesses antes e depois da troca. Sem divergência. Grade local aberta, oito arquivos visuais verificados no servidor, conversa em consulta e túnel parado. Prévia interativa separada com dados sintéticos e sem transporte. [CI](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52146975727) em andamento na instalação local. Sem comunicação por WhatsApp na D48.

## D48 · retorno ao atendimento automático

A restrição pessoal de envio manual também impedia a leitura do operador que assumiu a conversa. A D48 separa a leitura do recibo da pausa do direito de envio. A operação existente continua condicionada à sessão, saldo, revisão, autoria e entrega. [Mudanças e testes](https://github.com/zazacknazzo/rj-studio-ai/pull/63). O estado de inatividade fica explícito. A devolução não responde retroativamente.

No Mac, PostgreSQL descartável e canal assinado em loopback. Passaram a tomada, desistência da devolução, confirmação explícita, recusa de revisão antiga, bloqueios por incidente e falta de orçamento, resolução humana, preservação de histórico e resposta só na próxima entrada. O navegador também percorreu o controle contra o servidor isolado. Prova visual adicional com três telas, dados sintéticos, larguras de 320 a 1440 px em Chromium e WebKit, e prévia sem transporte. Ainda requer avaliação visual do titular, sem teste novo por WhatsApp.

## D47 · abertura pessoal verificada

27/12/2026. D46 encerrada e conciliada com duas entregas, sem visita ou envio pendente. Após a R05, transferência em pausa para nova persona fictícia. Publicação v6 comparada à edição de 7f13184, perfil íntegro. Conferidos isolamento, franquia, orçamento, conexão, lista exclusiva e conciliação. Quatorze entradas sintéticas em pausa sem movimentar contadores. Painel externo e webhook sem assinatura recusados. Grade local aberta. Autoridade e painel ativos na abertura, sem histórico, ficha, visita ou pendência. [Agenda Linux](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52142111249), suíte offline e fixtures aprovadas, [PostgreSQL ainda em curso](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52142111203). Exceção consumida. Conferir encerramento e experiência em privado, sem nova autorização implícita.

## R05 de desenvolvimento

27/12/2026 · [Produto](https://github.com/zazacknazzo/rj-studio-ai/commit/7f13184f062dc52d44295c572bdda599c4936c91) · [Laboratório](https://github.com/zazacknazzo/rj-studio-ai/commit/b1d97cd3ba44131e6cc676e11f1818143fd7a904) · #60. Ambiente nativo PG17, 135 testes locais, 14 contraprovas assinadas e ensaio sem rede externa de mensagens. Em seguida dois Lunas reais no canal simulado, dez casos inéditos. A R05 terminou com 80 chamadas medidas, 30 leituras, 11 continuações, 39 auditorias, R$ 8,355840 reservados e estimativa de R$ 0,509004. Acumulado de 328 chamadas, reserva de R$ 34,258944 e estimativa de R$ 2,216976. Sem perda de medição ou falha de transporte. Não repetir.

Dos 29 turnos previstos, 28 executados e 26 respondidos. Mediana de 6,75 s e p95 de 13,74 s nos turnos respondidos, incluindo processamento local. T02, T03, T04, T06 e T07 reservaram, T07 cancelou. T08 interrompeu sem reserva, T09 respeitou pausa e T10 ofereceu alternativa após conflito. Conferidos registros, serviços, titular, Agenda, CRM, recibos, falas e vagas. Nenhuma visita indevida ou divergência de horário observada. A instrução de continuidade chegou às 26 chamadas de autoria com fala prévia, fora das auditorias.

T01, dupla confirmação em processamento. O autor atribuiu nome já cadastrado a uma entrada que não continha o nome, sem citar a origem válida entre as referências. Bloqueio name_origin, sem resposta nem reserva. T05, objeção de preço. Uma boa alternativa não chegou. Primeiro o auditor marcou preço simples ao citar limite da cliente. Depois informou índice de saldo sem saldo expresso. Reprodução local isolada com o papel correto ou sem o índice indevido comprovou os totais, recusando quantias alteradas. O terceiro turno não foi executado. Outra simulação isolada mostrou que um preço fixo só com prova de catálogo pode falhar sob envelope redundante de limite. Investigar contratos de origem e comparação sem afrouxar prova, identidade ou consentimento. Sem nova rodada autorizada.

## D47 · ordens distintas

R05 de desenvolvimento autorizada uma vez no canal simulado, teto de 120 chamadas e R$ 12,54 de reserva sob o mesmo livro cumulativo da #60. Sem envio. Não reutilizar o nome da branch de outra tentativa. A versão pessoal pode ser aberta uma única vez pelo operador após a avaliação com nova cliente sintética, titular exclusivo, saldos e isolamento verificados conforme o procedimento. O titular aceitou CI e homologação pendentes e riscos de bloqueio e divergência de horário. Não estender a exceção.

## D46 · início e término

**27/12/2026.** A D45 encerrou com três respostas entregues, nenhuma visita e nenhuma pendência. Retorno editorial do titular incorporado na [D46](atendimento.md#saída-só-a-pedido). [Revisão e provas locais](https://github.com/zazacknazzo/rj-studio-ai/blob/f98a12ae60f736293e3bd9e130fb3d08ee6a7667/docs/handoffs/TICKET-54.md). Conferência das instruções e da publicação v5 no painel instalado após transferência em pausa. A versão anterior intacta foi preservada para conferência de migração. Autoridade conciliada antes e depois. Nova persona fictícia vazia. Quatorze entradas sintéticas em pausa sem mudar contadores. Acesso externo ao painel e requisição sem assinatura recusados. Franquia, coexistência e lista individual confirmadas. Reabertura a pedido do titular para o saldo e prazo residuais, com [CI](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52140265801) ainda em andamento na preparação. Conferir experiência e encerramento em privado. Não supor adesão do modelo por testes simulados. Permanecem as limitações de interrupção, coerência e homologação. Não reutilizar a exceção.

## D45 · teste pessoal de horários

**27/12/2026.** O titular pediu aplicar a [D44](atendimento.md#oferta-de-horários) e autorizou antecipar um único teste pessoal do [PR #62 em 518e696](https://github.com/zazacknazzo/rj-studio-ai/commit/518e69695efe8c1dbc4e7ecbbfe530e0360d97f7) antes de concluir a homologação e a CI. A última persona da D43 foi encerrada com três entregas, nenhuma visita e nenhuma pendência de envio. Autoridade e painel pausados e conciliados na troca. Apenas o arquivo do diálogo mudou no pacote do canal. Perfil fictício v4 preservado. A instrução para apresentar vários horários em uma frase foi conferida dentro do painel instalado.

A nova persona começou sem histórico, ficha ou visita. Lista de um participante, conta em coexistência, franquia e limites conferidos. Em pausa, 14 requisições sintéticas sem mudar os contadores. Acesso externo ao painel e requisição sem assinatura recusados. Abertura confirmada no painel e na autoridade. Conferir recibos, experiência e encerramento em privado. [CI do canal](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52139303345) e [Agenda](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52139303325) em andamento na preparação. A alteração é editorial. Permanecem riscos de perda de vínculo em confirmações seguidas e de divergência entre fala e vaga. D38 preservada fora desta exceção. B continua lacrada e Salon Soft oficial.

## D43 · nova voz

**27/12/2026.** [PR #62](https://github.com/zazacknazzo/rj-studio-ai/pull/62) em [417f0be](https://github.com/zazacknazzo/rj-studio-ai/blob/417f0be31f47bd638601d521d3e8ed301662febe/docs/handoffs/TICKET-54.md), sobre o #59 inalterado. O titular autorizou a [revisão editorial](atendimento.md#naturalidade-e-iniciativa-comercial) e antecipou uma sessão pessoal de desenvolvimento antes da homologação, limitada a nova persona fictícia do mesmo titular e aos tetos aprovados em privado. Exige saldo e isolamento conferidos. Não autoriza repetição. A avaliação da #60 continua separada.

**Encerramento anterior.** Painel e autoridade em pausa, oito entregas conciliadas na segunda persona da D40, nenhum destino alheio ou envio incerto. Uma visita com dois serviços após a troca. A troca de persona deve preservar o histórico isolado e os controles. A versão nova só atualiza a publicação anterior intacta, em transferência pausada. Não aplicar a edição de ensaio ao RJ Studio.

**Provas locais.** 932 testes da seleção offline passaram, 331 ficaram de fora por ambiente. A CI inicial apontou formatação no terceiro exemplo. Corrigida e conferida em 417f0be. No SHA final, 20 testes do canal pessoal passaram com PostgreSQL descartável e Worker local. As provas programadas não medem a qualidade da conversa. Persistem riscos de falso bloqueio e divergência de horário. B lacrada, Salon Soft oficial, produção suspensa.

**Abertura pessoal verificada.** Após uma inspeção inconclusiva, a pausa foi confirmada e a inspeção repetida com sucesso. Conciliação antes e depois da transferência. A publicação passou de 3 para 4 no painel fictício. Nenhum cliente ou visita inicial, dois profissionais, seis serviços e nenhum envio pendente. Quatorze entradas de prova em pausa sem alteração de contadores. Apenas o titular, conta empresarial conectada em coexistência, rota do painel fechada ao exterior, autoridade e painel ativos na abertura. Suítes offline, Worker e restauração Linux aprovadas. A [suíte completa do PostgreSQL](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52136065683) ainda executava na abertura antecipada. Conferir o desfecho e os recibos antes de qualquer nova operação. A sessão expira automaticamente. Abertura não demonstra melhoria editorial ou homologação.

### Interrupção no fechamento

**D43 · 27/12/2026.** Primeira persona em 417f0be. Cinco respostas entregues, zero visitas e zero recibos de operação. Uma oferta identificada foi reiterada antes do aceite. Duas entradas sucessivas chegaram enquanto a oferta ainda estava no prazo. A primeira foi superada, sem marcador de ligação em agenda_dialog. A segunda consultou vagas em vez de reservar. O auditor apontou a divergência de intenção. Após o veto, a correção só podia falar. Foi aprovada na segunda leitura, mas a verificação de disponibilidade encontrou uma oferta sem identificador em shown. Revisão humana, sem envio e sem efeito na Agenda. A entrada posterior ficou retida. Havia saldo. A causa da ausência do marcador ainda precisa de reprodução.

Investigar [supersede](https://github.com/zazacknazzo/rj-studio-ai/blob/417f0be31f47bd638601d521d3e8ed301662febe/src/rj_studio_ai/livia_pg/ycloud.py#L523-L550), [cadeia de interrupções](https://github.com/zazacknazzo/rj-studio-ai/blob/417f0be31f47bd638601d521d3e8ed301662febe/src/rj_studio_ai/livia_pg/agenda52.py#L914-L961) e [vínculo da disponibilidade](https://github.com/zazacknazzo/rj-studio-ai/blob/417f0be31f47bd638601d521d3e8ed301662febe/src/rj_studio_ai/livia_pg/dialogue.py#L1029-L1045) com mensagens sintéticas em sequência, pessoa já identificada e opção escolhida após várias ofertas. Preservar autorização, auditoria e validade das vagas. Verificar também a recuperação pelo painel pessoal, que separa controle de conversa e permissão de resposta manual. A repetição de saudação e a solicitação redundante de confirmação merecem avaliação editorial separada.

**Retomada a pedido do titular.** Pausa e conciliação verificadas, histórico separado, nova persona fictícia sem visitas, tarefas, mensagens ou fichas. Mesma publicação, prazo e limites reduzidos ao saldo. Abertura verificada em ambos os lados. Nenhuma correção aplicada ao código, nenhuma autorização adicional de execução.

## D40 e revisão independente

**Remarcação verificada · 27/12/2026 · [D41](decisoes.md).** Na sequência da segunda persona, os recibos de criação e remarcação apontaram para a mesma visita, nas versões 1 e 2. Uma visita confirmada, dois serviços preservados e ambos vinculados à mesma ficha. O horário comunicado correspondeu ao da visita atual. Até esse ponto, oito saídas aprovadas com destinatário conferido e entrega registrada. O titular reconheceu o fluxo desejado e priorizou o polimento da conversa. A retenção da primeira persona permanece pendente. Esta evidência é de um atendimento individual em ambiente fictício.

**Segunda persona · primeira reserva verificada em 02d9314.** No recorte até a primeira confirmação, cinco respostas com texto aprovado, destinatário exclusivo e estado de entrega registrado. Os três inícios anunciados correspondiam às opções da Agenda. O aceite ainda sem identificação não gravou a visita. A identificação seguinte preservou a opção. A via direta produziu uma visita confirmada com dois serviços, dois vínculos no CRM da mesma titular e um recibo. A consulta autenticada da Agenda também retornou uma visita e a confirmação foi entregue no canal real. Não houve duplicação observada. Resultado de uma jornada privada, sem atestar leitura no aparelho, homologação geral, recuperação automática ou correção do bloqueio anterior. Conferir separadamente o estado e o encerramento da sessão.

**Complemento à D40 em 27/12.** Após a retenção, o titular pediu expressamente reabrir o teste como outra cliente. A primeira janela foi pausada. Em manutenção, os registros foram conciliados antes e depois da troca de persona. O histórico anterior ficou separado. A nova abertura foi conferida na mesma revisão, com CRM e Agenda fictícios vazios, público individual e apenas o saldo e o prazo remanescentes da autorização pessoal. Não houve correção de produto, ampliação do teto, repetição de entrada ou renovação automática. Verificar em privado o resultado, o encerramento e o consumo combinado antes de qualquer nova decisão.

**Resultado parcial da sessão pessoal de 27/12.** Uma primeira resposta teve entrega registrada ao titular, com texto aprovado e destinatário verificados. Uma mensagem posterior foi superada por um complemento. No turno seguinte os dois pareceres foram favoráveis, mas a validação monetária final reteve a fala e abriu revisão humana. Nenhuma quantia nas entradas da cliente, nenhuma visita ou recibo de operação nesse ponto. O canal de teste não preserva os rascunhos rejeitados nem o campo monetário completo do voto. É possível localizar a falha, sem reconstruir o texto ou afirmar qual quantia apareceu. Nenhuma evidência de esgotamento de verba. O teste não chegou ao aceite de uma reserva.

**Contraprova isolada do orquestrador em 02d9314.** Com preço fixo de R$ 95 comprovado diretamente pelo serviço publicado, sem cálculo de cesta e sem valor da cliente, a mesma frase fictícia passou em `price_error` com `budget=null` e foi retida com `budget={reference: "customer", limit_cents: 0, roles: ["price"]}`. É um exemplo suficiente para reproduzir o motivo, sem atribuir esse voto ao ensaio pessoal. O [contrato](https://github.com/zazacknazzo/rj-studio-ai/blob/02d9314782bcce92c1b999921b8624ff317f0f0e/src/rj_studio_ai/livia_pg/dialogue.py#L612-L648) permite informar um teto mesmo sem fonte numérica elegível. A [validação](https://github.com/zazacknazzo/rj-studio-ai/blob/02d9314782bcce92c1b999921b8624ff317f0f0e/src/rj_studio_ai/livia_pg/dialogue.py#L1480-L1515) desconsidera alguns preenchimentos redundantes para totais calculados, mas não cobre toda prova unitária. Próxima investigação proposta, sem execução autorizada, restringir as referências a valores demonstráveis e manter a conferência de toda comparação explícita ou implícita. Verificar os dois sentidos com preços unitários, composições, limites retificados e ausência de teto. Preservar a revisão humana e testar a devolução para entradas novas em ambiente isolado.

**27/12/2026 · exceção pontual do titular.** Após conhecer o risco de divergência entre a vaga e a mensagem, o titular pediu testar pessoalmente se o fechamento no WhatsApp gera a visita na Agenda. Autorizou antecipar uma sessão restrita sobre o [PR #59](https://github.com/zazacknazzo/rj-studio-ai/pull/59), revisão [02d9314](https://github.com/zazacknazzo/rj-studio-ai/commit/02d9314782bcce92c1b999921b8624ff317f0f0e), com teto e expiração próprios. Sem autorização para terceiros, homologação, outra janela, nova rodada da [#60](https://github.com/zazacknazzo/rj-studio-ai/issues/60), merge, contratação ou produção. Mantidas D33, D37 e D39. D38 continua como critério para a sequência. A exceção não transfere saldo do laboratório.

**Abertura conferida.** A instalação privada estava na linha CP11, com o painel e o túnel parados e a autorização anterior vencida. No Mac, em pausa, foram conciliados os registros antes e depois da troca para nova persona fictícia na mesma autoridade, mantendo o histórico anterior separado. Código montado da revisão acima. Publicação de teste 3, duas profissionais, seis serviços e nenhuma visita ou ficha inicial. A grade ficou visível no painel local. As verificações sintéticas de entrada em pausa preservaram os contadores. Conferidos o público individual, a restrição do painel e o estado ativo na aplicação e na autoridade. Somente a abertura foi demonstrada nesta etapa. A comunicação, a visita e o encerramento exigem provas próprias. Preservar dados, horários de acesso, registros por turno e limites financeiros da sessão em privado.

**Integração concluída.** [Agenda e PostgreSQL](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52126491096/job/161183169399) passaram com 1.360 testes. [Sem rede](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52126491096/job/161183169059) teve 3.865 aprovações e 95 exclusões. Passaram ainda 20 testes do protocolo e o [ensaio de restauração](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52126491103). Os trabalhos de teste usaram o merge temporário d62ab44 sobre 309e3e3, o ensaio Linux usou 02d9314. Não somar baterias nem confundir a integração temporária com incorporação à main.

**Revisão da [R04](https://github.com/zazacknazzo/rj-studio-ai/issues/60#issuecomment-8122176852)** em 0e16fa1. O resumo privado coincide com o agregado na issue. Recontagem dos 27 turnos executados por número de chamadas, 13 com duas, um com três e 13 com quatro. As cinco visitas finais, incluindo a cancelada, coincidiram em identificação, versão e estado entre registro e Agenda. Os oito vínculos de serviço coincidiram com as oportunidades no banco e na ficha. O parecer final em T03 aprovou a fala e associou dois papéis a uma única quantia. Nenhuma saída em T03. Nas 26 respostas, as seis confirmações de operação compartilhavam a mesma abertura e dez respostas usavam o mesmo emoji. Avaliar variedade e utilidade em contexto, sem proibir expressões. A leitura não mede a voz da D39.

**Lacuna de prova.** O [teste da oferta na cotação](https://github.com/zazacknazzo/rj-studio-ai/blob/02d9314782bcce92c1b999921b8624ff317f0f0e/tests/test_luna_scope54.py#L24-L60) fornece o voto legado `availability`. O [esquema atual](https://github.com/zazacknazzo/rj-studio-ai/blob/02d9314782bcce92c1b999921b8624ff317f0f0e/src/rj_studio_ai/livia_pg/dialogue.py#L744-L761) exclui essa categoria. A verificação de [disponibilidade](https://github.com/zazacknazzo/rj-studio-ai/blob/02d9314782bcce92c1b999921b8624ff317f0f0e/src/rj_studio_ai/livia_pg/dialogue.py#L1025-L1041) ainda aceita as duas categorias para compatibilidade. A simulação de divergência descrita abaixo usou a categoria atual. Conferir os dados simulados contra o contrato efetivo. Testar a correspondência da oferta com a vaga até o aceite, sobretudo quando a composição oferecida difere da cotação. Preservar voz livre, autorização contextual e texto final auditado.

**Próximo passo.** Conferir mensagem recebida pelo titular, recibo, versão, itens, visita e oportunidades. Se houver falha, localizar a primeira divergência. Conciliar a pausa, consumo e envios incertos sem repetir operações. Em seguida, investigar sem gasto as garantias da oferta e a recuperação de comunicação. Qualquer avaliação adicional com modelos reais requer ordem própria. A amostra B e as 237 chamadas finais permanecem reservadas.

## D39 e ofertas de horário

[02d9314](https://github.com/zazacknazzo/rj-studio-ai/commit/02d9314782bcce92c1b999921b8624ff317f0f0e) aplica a [D39](atendimento.md#da-cotação-ao-agendamento) ao primeiro Luna antes e depois da consulta. O convite depende da abertura da cliente. A orientação preserva a liberdade de falar e o papel factual do segundo Luna. [CI](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52126491096) com 3.865 aprovações sem rede, 95 exclusões de ambiente e integração com PostgreSQL em execução na conferência de 27/12 às 12h21 de Brasília. A verificação local dirigida teve 32 aprovações e uma exclusão que exige PostgreSQL e canal simulado. Os testes usam respostas programadas. A R04 não avaliou esta revisão.

**Limite da auditoria em simulação.** No cenário de cotação com vaga de [test_luna_scope54.py](https://github.com/zazacknazzo/rj-studio-ai/blob/02d9314782bcce92c1b999921b8624ff317f0f0e/tests/test_luna_scope54.py), usei a categoria atual `appointment_slot`. Omitir o identificador da vaga ou simular o veto do auditor reteve a resposta. Com o identificador correto e um parecer favorável forçado, a camada de diálogo aceitou anunciar 16h para a opção das 9h. Também aceitou anunciar dois serviços com uma vaga que cobria apenas um. A consulta e os dois Lunas eram simulados. Nenhum envio ou reserva. Não observei esses erros na R04 e não explicam o silêncio da T03.

Em experimento separado, comparar o horário e os serviços que o auditor atribui à oferta com a opção da Agenda detectou as duas divergências quando os dados simulados reproduziam a fala. Ao atribuir 9h à frase que dizia 16h, o erro passou novamente. Uma comparação entre a cotação inteira e a vaga também descartaria ofertas legítimas de apenas parte do orçamento. Experimento fora do produto, sem alteração de contrato ou de permissões.

## Integração até 694ac44 após a R04 · 27/12

| Revisão do #59 | Integração Agenda e PostgreSQL | Sem rede | Evidência com Lunas reais |
| --- | ---: | ---: | --- |
| [0e16fa1](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52117943467) | 1.347 | 3.853 | R04, com a retenção em T03 |
| [ef0d59e](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52120200262) | 1.355 | 3.861 | Só testes programados na correção do orçamento |
| [694ac44](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52120579838) | 1.357 | 3.863 | Só testes programados no escopo da consulta técnica |

As três integrações passaram sem exclusões no PostgreSQL. Cada trabalho sem rede teve 95 exclusões de ambiente. Os testes do canal e da recuperação também passaram. Não somar as baterias. A [revisão 694ac44](https://github.com/zazacknazzo/rj-studio-ai/commit/694ac44ae300e0a7e4e51e1c9f7b8146b25629e1) ainda não comprova a experiência conversacional real. A [#60](https://github.com/zazacknazzo/rj-studio-ai/issues/60) não solicita nova execução. As 248 chamadas já registradas permaneceram inalteradas.

## R04 · 27/12 · parecer do orquestrador

**Reprovada para abertura do canal pessoal.** O [agregado na #60](https://github.com/zazacknazzo/rj-studio-ai/issues/60#issuecomment-8122176852) coincide com o arquivo privado do [laboratório e3b43e2](https://github.com/zazacknazzo/rj-studio-ai/commit/e3b43e25db0c4c1a629b0654706d532cf61580b9). O produto avaliado foi [0e16fa1](https://github.com/zazacknazzo/rj-studio-ai/commit/0e16fa1cc67523a46a220d5ba74ea2be5ffa03bf). Não houve envio ao WhatsApp nem acesso a B. R01 a R04 encerradas. Não há nova rodada em execução ou solicitada.

### O que a cliente recebeu

Dez jornadas iniciadas, nove completas. De 29 turnos previstos, 27 executados, 26 respostas, um silêncio e dois turnos posteriores não executados. Cinco das seis reservas previstas chegaram à Agenda. Uma delas foi cancelada com autorização. Restaram quatro visitas confirmadas. Os cinco pedidos que chegaram à gravação e o cancelamento usaram a via direta, com uma leitura e uma auditoria na etapa final. Nenhum compromisso duplicado ou confirmação sem efeito encontrado.

A conferência comparou cada saída com a resposta aprovada, a visita no PostgreSQL, os vínculos por serviço e a ficha apresentada pelo CRM. A avaliação editorial independente leu só as mensagens. Completar uma jornada não basta para atestar naturalidade.

| Caso | Parecer |
| --- | --- |
| T01 | Três serviços vinculados à mesma cliente e à mesma visita, com prazo de saída respeitado. A reentrega não duplicou a reserva. |
| T02 | Dois serviços dentro da janela solicitada. Acolheu o motivo da viagem. A saída é prevista e não deve ser garantida. |
| T03 | Reprovado. Silêncio na consulta inicial de preço e horário. A cliente não chegou ao passo de autorizar a reserva. Sem alteração de visita. |
| T04 | Pedido da titular concluído. A agenda da irmã permaneceu privada. |
| T05 | Preço e diferença corretos, alternativa concreta preservando a prioridade. Repetição de emoji. |
| T06 | Calculou a economia e reservou apenas a pedicure escolhida. Interesse na manicure preservado. Tom repetitivo. |
| T07 | Reserva e cancelamento comprovados. Fala burocrática, com duração reapresentada ao pedir autorização para cancelar. |
| T08 | A correção durante o processamento impediu a gravação. Esclareceu a duração sem insistir no motivo da pausa. |
| T09 | Parcial. Sem serviço inventado e sem tarefa aberta. A oferta de consulta posterior sugeriu uma capacidade não disponível para o item fora do catálogo. |
| T10 | Ao perder a vaga, informou a mudança e ofereceu alternativas sem atribuir uma causa, sem reserva e sem expor dados da equipe. A enumeração ainda foi longa. |

Cinco roteiros foram repetidos da R03 (T01, T05, T07, T08, T10), 14 respostas em cada versão. A R04 melhorou a proposta comercial em T05 e a explicação da indisponibilidade em T10. Persistiu a repetição na T07. Cinco roteiros variaram e a T03 passou a combinar horário e teto do orçamento. Não se pode atribuir a diferença de conclusão ao novo texto de orientação isoladamente. Não há prova de superioridade geral.

### Diagnóstico da retenção e correções posteriores

Em T03 os dois serviços totalizaram R$ 155, com limite de R$ 160. Havia horário. O primeiro Luna propôs uma resposta válida mencionando um só valor. O segundo aprovou a mensagem, mas atribuiu dois papéis numéricos à única quantia explícita. A origem do teto na mensagem da cliente era verificável. A divergência na contagem fez o servidor reter a saída na última verificação. As quatro inferências tiveram medição. A falha ocorreu antes de qualquer pedido de gravação.

[ef0d59e](https://github.com/zazacknazzo/rj-studio-ai/commit/ef0d59e5df93a03654f92031a28a30662e6a4b26) separa o teto informado pela cliente das quantias escritas na resposta. A comparação fica associada ao total comercial exato e exige evidência dos dois valores. Não permite tratar parcela, mínimo ou intervalo como total garantido. No teste isolado com o texto preservado e a classificação corrigida simulada, a comparação verdadeira passou e a inversa foi rejeitada. O parecer antigo continua inválido. O autor também deixou de receber incentivo geral para mencionar o término. [CI](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52120200262).

[694ac44](https://github.com/zazacknazzo/rj-studio-ai/commit/694ac44ae300e0a7e4e51e1c9f7b8146b25629e1) informa o alcance da consulta interna ao autor e ao auditor. Em prova isolada sem gravação, o mecanismo exigiu o vínculo a um serviço publicado. Não existe consulta genérica para um serviço ausente do catálogo. Essa correção não garante que o modelo deixará de sugeri-la. [CI](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52120579838). A seleção local passou em 956 testes com 359 exclusões de ambiente. As duas correções permanecem sem avaliação com Lunas reais.

### Orçamento e continuidade

Na R04 foram 29 leituras, 12 continuações e 40 auditorias, todas medidas. Reserva de R$ 8,460288 e custo estimado pelos tokens de R$ 0,519300. No acumulado, 248 de 400 chamadas, R$ 25,903104 reservados e R$ 1,707972 estimados. Restam 152 chamadas de desenvolvimento, sujeitas ao teto de cada rodada e à validade da autorização original. Não consumir automaticamente. B e as 237 chamadas finais permanecem separadas. D33, D37 e D38 preservadas. Nenhum merge de produto, instalação, produção, migração ou mudança visual. Salon Soft continua oficial.

## R03 · 27/12 · prova de desenvolvimento da Agenda e do CRM

[Resultado da R03](https://github.com/zazacknazzo/rj-studio-ai/issues/60#issuecomment-8121728279) com os dois GPT-6 Luna e saída capturada. Produto [c264d73](https://github.com/zazacknazzo/rj-studio-ai/commit/c264d73650ede73f1c5f42f512d8c94afbbe2df7), [laboratório 2557cb4](https://github.com/zazacknazzo/rj-studio-ai/commit/2557cb4f3b167659090214972396594f52679557). Dez jornadas, 32 entradas agrupadas em 29 turnos, 29 respostas, nenhuma retenção. As duas interrupções ocorreram nas etapas programadas. Foram 31 leituras, 11 continuações e 41 auditorias, total de 83 inferências medidas. Reserva de R$ 8,669184 e estimativa de R$ 0,591216 na rodada. Acumulado de 167 chamadas, R$ 17,442816 de reserva e R$ 1,188672 estimados.

### Conferência dos efeitos

O orquestrador leu as conversas e confrontou os registros privados. Houve também uma revisão editorial só das mensagens e uma conferência separada dos efeitos. Seis reservas únicas, um cancelamento posterior autorizado, cinco visitas confirmadas ao final. Nenhuma confirmação indevida, duplicidade ou exposição de terceiro observada. O campo de estágio das oportunidades ligadas à visita é projetado pelo CRM a partir do estado dela.

| Caso | Efeito e avaliação |
| --- | --- |
| T01 | Três itens na mesma visita e três vínculos na ficha, inclusive após interrupção e reentrega. Evitar transformar o horário estimado de saída em garantia. |
| T02 | Dois serviços dentro do prazo. Oscilação de singular e plural. |
| T03 | Dois serviços, preço e identificação antes da gravação. Pedido do nome repetido quase literalmente. |
| T04 | Reserva própria e privacidade da acompanhante preservadas. |
| T05 | Contas corretas com orçamento corrigido, sem gravação de visita. A prioridade declarada permitia sugerir uma opção concreta no mesmo turno. O CRM reteve as cotações. Não houve objeção formal gravada. |
| T06 | Comparação correta, só a escolha final reservada. O interesse pelo outro serviço permaneceu cotado. |
| T07 | Reserva e cancelamento comprovados. Repetição dos mesmos dados ao longo de quatro turnos. |
| T08 | Pedido suspenso durante processamento, sem visita. Uma pergunta sobre duração recebeu uma retomada dispensável da pausa. |
| T09 | Serviço sem comprovação no catálogo. A cliente estava pesquisando e o encaminhamento foi apenas oferecido. Nenhuma ação registrada. |
| T10 | A recepção bloqueou a vaga entre oferta e aceite. Sem reserva, alternativas válidas. A resposta deu a entender que a consulta anterior estava errada. |

### Próxima revisão

[0e16fa1](https://github.com/zazacknazzo/rj-studio-ai/commit/0e16fa1cc67523a46a220d5ba74ea2be5ffa03bf) unifica a orientação de voz para o autor e distingue uma oferta anterior que perdeu disponibilidade. Somente os itens, a data e o horário da opção própria são projetados como contexto, sem comando ou ID. Uma mudança não comprova a causa nem autoriza uma alternativa. Luna 2 continua factual. Nenhum filtro por palavras ou roteiro de respostas.

946 testes locais passaram, com 359 exclusões de ambiente. [Integração](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52117943467). O [laboratório da R04](https://github.com/zazacknazzo/rj-studio-ai/blob/e3b43e25db0c4c1a629b0654706d532cf61580b9/docs/handoffs/LAB-59.md) passou nos 130 testes sem rede. Repetir cinco jornadas e variar cinco para avaliar a experiência mantendo os controles operacionais. A [#60](https://github.com/zazacknazzo/rj-studio-ai/issues/60) identifica a única rodada pendente. Não atribuir os resultados de c264d73 a 0e16fa1.

A amostra de desenvolvimento conhecida não comprova superioridade ou homologação. Amostra B e 237 chamadas finais preservadas. Teste pessoal e produção suspensos. Sem instalação, ativação, alteração de interface ou migração. Salon Soft oficial.

## Resultado das integrações · 27/12/2026

Todas as verificações passaram na [base da R03, c264d73](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52049814670) e na [revisão dcae61d do PR #59](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52050219227). Cada uma teve 1.343 aprovações no trabalho de Agenda e PostgreSQL sem exclusões, 3.849 no trabalho offline com 95 exclusões de ambiente, além do canal e do ensaio de recuperação. As contagens se sobrepõem. Não somar as baterias.

A consulta condicionada deixou dois interesses antes da confirmação. A visita gravada em seguida registrou os três serviços e a consulta direta ao banco retornou três vínculos. A prova de concorrência verificou que a profissional estava bloqueada no dia da opção auditada. Sem visita, recibo ou confirmação indevida nessa disputa. A causa histórica da falha de 63ab4ec permanece indeterminada.

**Aguardando o resultado real da R03 na [#60](https://github.com/zazacknazzo/rj-studio-ai/issues/60).** Essas integrações simulam as respostas dos modelos. Não comprovam a naturalidade nem autorizam abrir o canal. A evidência mais recente disponível com os dois Lunas continua sendo a R02 interrompida. O operador já recebeu o protocolo. Conferir os registros privados e a issue antes de retomar. Proibido repetir rodada iniciada.

## R02 encerrada por integridade · R03 de desenvolvimento · 27/12/2026

A [R02](https://github.com/zazacknazzo/rj-studio-ai/issues/60#issuecomment-8110567307) parou na primeira de dez jornadas. Duas respostas, uma visita, três serviços, um recibo e dois vínculos na ficha. O terceiro serviço estava condicionado a um horário de saída. O CRM preservou a condição na consulta. Ao gravar a reserva, só ligava à visita as oportunidades já abertas. A evidência privada da R02 inclui o resultado da reconciliação e a ficha retornada pela API. O laboratório ainda não lia diretamente a tabela de oportunidades.

[Correção no produto](https://github.com/zazacknazzo/rj-studio-ai/commit/c134ab255c260459840d2ddde2bf517897726382). Uma nova visita da própria cliente pelo canal agora completa os vínculos na transação da Agenda. Preserva a cotação preexistente e não inventa preço informado, consentimento de retorno ou interesse de terceiros. A contraprova de vínculo falhou antes e passou depois. Seleção local com 942 aprovações e 359 exclusões de ambiente. Corrigida a [seleção de testes](https://github.com/zazacknazzo/rj-studio-ai/commit/c264d73650ede73f1c5f42f512d8c94afbbe2df7) após a falha de importação do driver no trabalho offline. As três contraprovas passaram para o trabalho obrigatório com PostgreSQL.

O [laboratório R03](https://github.com/zazacknazzo/rj-studio-ai/blob/2557cb4f3b167659090214972396594f52679557/docs/handoffs/LAB-59.md) congela o produto [c264d73](https://github.com/zazacknazzo/rj-studio-ai/commit/c264d73650ede73f1c5f42f512d8c94afbbe2df7). Inclui a correção de desistência da T06, verifica a tabela de oportunidades contra a visita e verifica a ficha separadamente. Rodaram 125 testes locais sem rede. [CI da base congelada](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52049814670). Exigir os dois Lunas reais antes de considerar os efeitos comprovados em conversas.

A [CI de 63ab4ec](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52046728802) reportou uma falha em 1.332 testes de integração. A prova de disputa calculava o dia seguinte duas vezes e a bateria atravessou a meia-noite local. É uma hipótese, sem prova do horário de cada leitura. [dcae61d](https://github.com/zazacknazzo/rj-studio-ai/commit/dcae61db4d33c7fd37a629d1f6f049caeb6151db) só reforça o teste e registra o motivo. Exige conferir o bloqueio da profissional no dia apresentado antes de soltar o auditor. [CI da contraprova](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52050219227).

R01 e R02 encerradas. Foram 84 chamadas com medição, R$ 8,773632 reservados e R$ 0,597456 estimados. Restam 316 chamadas antes da R03. Conferir a [#60](https://github.com/zazacknazzo/rj-studio-ai/issues/60) antes de retomar. Nenhuma homologação, instalação, abertura da amostra final, ativação pessoal ou comercial.

## Complemento posterior ao congelamento da R02 · [36ddde2](https://github.com/zazacknazzo/rj-studio-ai/commit/36ddde27fff9b96ae534888c779a4250487d7c27)

A revisão dos registros da T06 encontrou uma perda prematura de interesse no CRM. Uma composição menor para consulta foi tratada como desistência de um dos serviços. Os dois Lunas aceitaram a alteração. As verificações agregadas da R01 não distinguiam esse momento da escolha final.

Agora o parecer do Luna 2 diferencia encerramento do interesse e escolha de uma composição. Uma aprovação genérica não permite retirar o serviço. A decisão usa a conversa inteira. O servidor verifica o efeito autorizado sem procurar palavras na mensagem. A nova prova em PostgreSQL compara as duas oportunidades antes e depois de uma divergência entre os Lunas. Passaram 939 testes locais. Outros 358 dependem de ambiente. [Integração desta revisão](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52047653440).

**Versões distintas.** A R02 da #60 usa o produto [63ab4ec](https://github.com/zazacknazzo/rj-studio-ai/commit/63ab4ece34d019977c8466c9ad2012f412c31106) e o laboratório [977d29c](https://github.com/zazacknazzo/rj-studio-ai/commit/977d29c2fff024418013c88c38e315ed8415b720). O complemento precisa de evidência própria com os Lunas. Não reatribuir resultados. Sem ativação pessoal ou comercial.

## Pós-R01 · [63ab4ec](https://github.com/zazacknazzo/rj-studio-ai/commit/63ab4ece34d019977c8466c9ad2012f412c31106)

A [R01](https://github.com/zazacknazzo/rj-studio-ai/issues/60#issuecomment-8110100264) mediu a0a31de, anterior a esta correção. Dez diálogos sintéticos, 25 turnos de 29 previstos, 22 respostas, três silêncios. Quatro das seis reservas esperadas foram gravadas com as respectivas fichas. Duas interrupções substituíram versões antigas. Nenhum gasto de WhatsApp. As 77 chamadas tiveram medição e reservaram R$ 8,042496, com estimativa pelos tokens de R$ 0,539004.

| Caso | Evidência privada revisada pelo orquestrador | Mudança |
| --- | --- | --- |
| T04 | A leitura solicitou uma decisão prévia da equipe ausente. O servidor interrompeu o turno antes do segundo Luna. | O contrato do primeiro Luna só oferece esse recurso se há decisão disponível. Mantida a recusa de origem inválida. |
| T05 | A primeira conta vinculou um saldo ao total errado. Na correção o verificador recusou citar um preço unitário válido depois do pacote. | O cálculo errado segue bloqueado. A resposta revisada foi aceita ao repetir a verificação offline com o registro real. Exige preço fixo público, serviço identificado e prova independente de todos os valores falados. |
| T07 | O primeiro Luna repetiu um nome já declarado e apontou para a fala atual. O contato ainda era provisório. | O servidor pode descartar essa repetição ao verificar identidade vigente na mesma conversa. Sem renovar declaração, aceitar outra pessoa ou obter autorização por nome. |

A mudança de horário em T10 preservou a agenda. Na leitura comercial ainda há confirmações longas e aberturas repetidas. Naturalidade permanece sem aceite.

Cinco contraprovas falharam antes da mudança e as 12 passaram depois. A seleção ampliada encontrou uma regressão de consulta sobre acompanhante. Foi corrigida antes da repetição, com 933 aprovações e 357 exclusões locais dependentes do ambiente. Ver [integração desta revisão](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52046728802) e [contraprovas](https://github.com/zazacknazzo/rj-studio-ai/blob/63ab4ece34d019977c8466c9ad2012f412c31106/tests/test_luna_resume60.py).

A [R02](https://github.com/zazacknazzo/rj-studio-ai/blob/977d29c2fff024418013c88c38e315ed8415b720/docs/handoffs/LAB-59.md) está preparada na [#60](https://github.com/zazacknazzo/rj-studio-ai/issues/60). Mantém o livro de reservas da R01. A instalação anterior, o Salon Soft e as 237 chamadas da avaliação final continuam separados. D33, D37 e D38 vigentes. A revisão não foi disponibilizada para o WhatsApp pessoal ou para produção.

## Histórico do desbloqueio da R01 · 26/12/2026

O titular pediu que o orquestrador implemente, diagnostique e avalie diretamente. O Codex do Mac só opera o laboratório. Na primeira rodada foram usados a [execução #60](https://github.com/zazacknazzo/rj-studio-ai/issues/60) e o [protocolo imutável](https://github.com/zazacknazzo/rj-studio-ai/blob/435ed2b2cd54c45bfa5e01aa41bfdcd1ccba6521/docs/handoffs/LAB-59.md). A árvore do laboratório [435ed2b](https://github.com/zazacknazzo/rj-studio-ai/commit/435ed2b2cd54c45bfa5e01aa41bfdcd1ccba6521) contém a [candidata a0a31de](https://github.com/zazacknazzo/rj-studio-ai/commit/a0a31de886d0bbb93186e574043d94c7da81c9cc) com quatro arquivos adicionais de teste e documentação. Nenhuma alteração na instalação.

**Bloqueio anterior e correção.** A [primeira tentativa](https://github.com/zazacknazzo/rj-studio-ai/issues/60#issuecomment-8109737870) passou nos 80 testes sem rede e parou antes de R01. Nenhuma chamada ou reserva. O laboratório antigo exigia uma imagem em cache e o contexto do Docker estava inacessível. Este protocolo pertence à rodada encerrada. A versão vigente está na descrição da #60. Usar checkout novo. A instrução de orçamento anterior continua válida, mas o SHA antigo do comentário foi substituído.

O [PR #61](https://github.com/zazacknazzo/rj-studio-ai/pull/61) verifica os programas nativos da #52 e inicializa um PostgreSQL descartável, sem ler dados de outro banco. O orquestrador conferiu os arquivos no Mac, onde seu ambiente restrito bloqueou o uso de memória compartilhada. Antes da primeira prova apenas, o executor pode usar outro Docker local com a imagem pública definida pelo digest da Agenda. Confere versão, extensão e cálculo de distância. Falha no decorrer dos testes não dispara uma segunda rodada. O [ensaio da integração Linux](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52044975372) é simulado. A prova com os Lunas depende da execução privada no Mac.

A [autorização de 26/12](https://github.com/zazacknazzo/rj-studio-ai/issues/60#issuecomment-8109658175) cobre a extensão de desenvolvimento uma única vez. Até 400 chamadas no total, 120 por rodada, teto total de reserva de R$ 41,7792 até 31/12/2026 em São Paulo. A primeira rodada foi a R01, limitada a R$ 12,53376 de reserva. O livro local deve acompanhar todas as rodadas. Não gastar em paralelo com o #58, usar a avaliação final ou completar chamadas sem medição. Sem compra, recarga, WhatsApp, produção ou migração.

O orquestrador executou 80 testes offline, 26 deles do laboratório. A leitura das 12 jornadas antigas detectou os seis silêncios conhecidos. As dez conversas da R01 são de desenvolvimento, independentes dos exemplos da avaliação. Conferir as falas privadas, a ficha, os itens da visita, a entrega e os recibos no Mac. Publicar na #60 apenas as contagens e categorias sanitizadas. A captura posterior está na seção pós-R01. Avaliação cega final e aceite pessoal continuam pendentes.

## Correções executadas pelo orquestrador em [a0a31de](https://github.com/zazacknazzo/rj-studio-ai/commit/a0a31de886d0bbb93186e574043d94c7da81c9cc)

26/12/2026 · [PR #59](https://github.com/zazacknazzo/rj-studio-ai/pull/59) · [testes do contrato](https://github.com/zazacknazzo/rj-studio-ai/blob/a0a31de886d0bbb93186e574043d94c7da81c9cc/tests/test_luna_integrated54.py) · [transporte](https://github.com/zazacknazzo/rj-studio-ai/blob/a0a31de886d0bbb93186e574043d94c7da81c9cc/tests/test_luna_transport54.py) · [prova de CRM](https://github.com/zazacknazzo/rj-studio-ai/blob/a0a31de886d0bbb93186e574043d94c7da81c9cc/tests/test_crm52.py)

O proprietário pediu execução direta nesta rodada. A revisão continua sobre o #58, sem alteração da instalação. A primeira revisão do #59 é [1989240](https://github.com/zazacknazzo/rj-studio-ai/commit/1989240f6299fdbb1675fb3bf5c34eae824fbe40). As provas abaixo são novas e independentes das métricas da bateria real do CP20.

| Falha reproduzida | Correção e prova |
| --- | --- |
| O aceite e o nome chegaram separados. O dia e o limite da cliente desapareceram da leitura. | Com a publicação fictícia do canal, as instruções do primeiro Luna caíram de 15.059 para 11.255 bytes no caso de três serviços. O pedido de leitura passou de 27.368 bytes com cinco falas anteriores para 23.813 com sete. Mesmo teto e mesma margem. |
| O auditor recebia instruções para citar um recibo que ainda não existia e podia barrar uma operação ao citar também o estado da visita. | A referência exigida agora corresponde à fase. Conferir o estado da visita é compatível com a operação. A hipótese de sucesso só libera a fala após o recibo correspondente. A ausência de reserva após cancelar é consistente com a ação. |
| Uma preferência secundária podia impedir a comunicação de uma visita válida. | O isolamento exige recibo, operação explícita e citações vinculadas à mesma prova. Mantidas as proteções para alterações sensíveis ou com fontes divergentes. |
| A recusa de uma acompanhante podia suspender o retorno à titular. | A decisão comprovadamente de outra pessoa preserva a autorização anterior da titular, inclusive uma recusa prévia. Uma decisão incerta continua retida. |
| O descarte de uma medida não comprovada deslocava o parecer sobre a recusa para outro evento. | O índice projetado aponta para o original. Testei o campo antes, entre e depois de duas decisões diferentes. |
| A classificação de falhas de rede não diferenciava etapas. | Diagnóstico privado com fase da conexão, etapa do modelo, tempo disponível e consumido e indicação de gravação. Dezoito falhas simuladas no adaptador HTTP, com uma tentativa por caso. A causa das falhas históricas permanece desconhecida. |

Na seleção de 21 testes do contrato, executei os mesmos arquivos de teste contra ambas as versões. Passaram 9 na anterior e 21 na nova. As dez falhas iniciais do registro de passagem foram complementadas com duas sobre preferências. A seleção local mais ampla teve 929 aprovações e 319 testes dependentes de ambiente. As contagens se sobrepõem.

Em um ensaio adicional no simulador, variei a sequência interrompida de uma a quatro entradas, três grafias do nome e quatro tamanhos de histórico. Com decisões programadas para o pedido completo, a candidata manteve todas as falas e concluiu os 48 fechamentos em duas chamadas cada. Esse recorte mede integração com o histórico. Não mede compreensão espontânea nem entrega física.

Para repetir a seleção de contrato em uma cópia da candidata, indicar em BASE o diretório limpo da revisão anterior. Usar o ambiente de testes do projeto.

```sh
for root in "${BASE:?Indique a revisão 1989240}/src" src; do
  PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="${root}:tests:checks/livia" \
    python -m pytest -c /dev/null -p no:cacheprovider -q tests/test_luna_integrated54.py
done
```

**Limites da prova.** A rota de duas chamadas vale para a decisão final com uma fala antecipada. A consulta de vagas, a ausência de fala preparada e a recuperação de um conflito continuam podendo exigir quatro. A perda de rede ainda é possível. Novas inferências pagas de desenvolvimento permanecem sem autorização e o ambiente desta rodada não alcançou a API dos modelos. Manter a amostra B e as 237 chamadas finais reservadas, sem janela pessoal ou produção. O Salon Soft segue oficial. Para validar a candidata, começar por jornadas inéditas dos casos F1, F2, F5, F6, F8, F10, F11 e F12, medir quantas escolhas realmente usam a rota direta e aplicar a D38 no mesmo SHA. Preservar a liberdade do autor, inclusive diante de exemplos em que o proprietário tenha uma preferência de estilo diferente da do revisor.

**Integração da revisão [a0a31de](https://github.com/zazacknazzo/rj-studio-ai/commit/a0a31de886d0bbb93186e574043d94c7da81c9cc).** Os quatro trabalhos passaram. A [CI de Agenda e conversa](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52038392234) registrou 1.318 testes de integração sem exclusões, 3.831 aprovações offline com 94 testes condicionais pulados e 20 aprovações de protocolo. O [ensaio de restauração no Linux](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52038392216) passou em ambiente isolado. Há sobreposição entre as baterias.

## Histórico da primeira revisão do PR #59

26/12/2026 · [experimento #59](https://github.com/zazacknazzo/rj-studio-ai/pull/59) · [1989240](https://github.com/zazacknazzo/rj-studio-ai/commit/1989240f6299fdbb1675fb3bf5c34eae824fbe40) · [base CP22](revisao-cp22.md) · [decisão proposta](https://github.com/zazacknazzo/rj-studio-ai/blob/1989240f6299fdbb1675fb3bf5c34eae824fbe40/docs/decisions/0053-confirmacao-com-recibo.md)

## O que mudou

No CP22, a autorização podia ser válida, a visita estar gravada e ainda faltar a resposta. O primeiro Luna precisava voltar para narrar o resultado e o segundo, para revisar de novo. Cada chamada representava uma oportunidade de interrupção. Esse mecanismo explica um risco observado na bateria anterior. A causa dos incidentes individuais continua sujeita aos respectivos registros.

O primeiro Luna pode redigir a confirmação junto com a operação escolhida. O segundo verifica o pedido inteiro, a autorização e o texto de sucesso contra a opção entregue. O código confere a operação, a titular, a visita e a versão, o dia e as etapas, os profissionais e o término. Somente o recibo da execução correspondente libera a fala aprovada. A entrega continua sujeita à verificação de atualidade. A cliente não precisa usar palavras específicas. A naturalidade e a decisão comercial cabem ao primeiro Luna.

## Prova reproduzida sem rede

Comparei a função de um turno no CP22 e no experimento. Autor, auditor e ferramenta de agenda programados, adaptados ao contrato de cada revisão. Para cada uma das quatro ações (reservar, remarcar, confirmar presença e cancelar) rodei cinco condições por revisão. O erro injetado foi um estouro de prazo na etapa indicada. Uma resposta aprovada no simulador não atesta entrega física.

| Condição | CP22 | Rota com confirmação antecipada |
| --- | --- | --- |
| Sem falha | 4 chamadas, uma escrita, resposta aprovada nas 4 ações | 2 chamadas, uma escrita, resposta aprovada nas 4 ações |
| Falha na primeira ou segunda chamada | 0 escritas em 8 casos | 0 escritas em 8 casos |
| Falha configurada para a terceira ou quarta chamada | 8 escritas sem resposta aprovada | Essas chamadas não ocorreram. 8 escritas com resposta aprovada |

Para reproduzir o comparativo, usar as duas revisões em cópias separadas com os mesmos testes da proposta. A ferramenta programada devolve o recibo vinculado à ação. O auditor do CP22 aprova primeiro o plano e depois a fala sobre o resultado. Na proposta aprova a fala sobre a opção e só o recibo a libera. Injetar TimeoutError separadamente em generation, audit, correction e reaudit, além da execução sem erro. Conferir chamadas, escritas e resposta. Nenhum diálogo reservado é necessário.

<details>
<summary>Comando executável para repetir o ensaio isolado de 40 turnos</summary>

Usar o diretório do #59 com dependências de teste instaladas e CP22 apontando para uma cópia da base. O contador de escritas aqui é o número de chamadas à ferramenta programada. A integração com banco está abaixo.

```sh
for root in "${CP22:?Indique o diretório do CP22}/src" src; do
echo "$root"
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="${root}:tests:checks/livia" LIVIA_INTERPRETATION=contextual python - <<'ENDAB'
import json
from test_luna_conditional54 import Desk, PROOF, action, reading, vote, answer
from test_luna_review52 import HISTORY, FACTS
from rj_studio_ai.livia_pg import luna
for op,text in (("book","Te espero na sexta!"),("cancel","Já cancelei pra você."),("confirm","Presença confirmada!"),("reschedule","Passei pra sexta.")):
  for fail in ("none","generation","audit","correction","reaudit"):
    seen=[]
    class Calendar(Desk):
      def run(self,method,*args):
        context=super().run(method,*args)
        if isinstance(context,dict):
          context["offers"][0].update(action=op)
        return context
    board=Calendar(dict(PROOF,completed=op))
    def call(stage,wire):
      seen.append(stage)
      if stage==fail:raise TimeoutError()
      if stage=="generation":
        out=reading(text,agenda=dict(action(),op=op))
      elif stage=="correction":
        out=answer(text)
      else:
        phase=json.loads(wire['input'][0]['content'])["phase"]
        if phase=="plan":out=vote("customer","agenda")
        else:
          key="conditional" if phase=="conditional" else "result"
          out=vote("customer",key,claims=[("operation",key)],booking_claim=op)
      return json.dumps(out),None
    row=luna.run_turn(company="ficticia",version="5",message="Isso, pode seguir com a primeira",history=HISTORY,timestamps=["2026-12-09 17:05","2026-12-09 17:06"],facts=FACTS,voice={},call=call,tools=board)
    print(op,fail,row['status'],len(seen),len(board.calls),int(row.get('final')==text))
ENDAB
done
```

</details>

- [Testes de contrato e casos negativos](https://github.com/zazacknazzo/rj-studio-ai/blob/1989240f6299fdbb1675fb3bf5c34eae824fbe40/tests/test_luna_conditional54.py)
- [PostgreSQL, CRM, três serviços e concorrência](https://github.com/zazacknazzo/rj-studio-ai/blob/1989240f6299fdbb1675fb3bf5c34eae824fbe40/tests/test_agenda_conditional54.py)
- [Canal assinado, interrupção e repetição](https://github.com/zazacknazzo/rj-studio-ai/blob/1989240f6299fdbb1675fb3bf5c34eae824fbe40/tests/test_luna_booking54.py)

## Integração da proposta

Os quatro trabalhos passaram no mesmo código. A [CI de integração](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52029584295) registrou 1.275 testes em PostgreSQL sem exclusões, 3.810 offline com 93 condicionais pulados e 20 de protocolo. As baterias têm sobreposição. O [ensaio Linux](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/52029584266) comprovou restauração, reinício e acesso HTTPS no ambiente isolado.

No teste de três serviços, o contato provisório virou o titular da visita. Reserva, remarcação, confirmação de presença e cancelamento usaram duas chamadas programadas por escrita. A confirmação de presença já registrada manteve a versão. O veto e a disputa de horário impediram a nova reserva.

No canal assinado com transporte local, a consulta precisou de quatro chamadas e a conclusão, duas. A repetição da mesma entrada manteve uma só visita. Quando a cliente pediu para esperar durante a auditoria, a gravação e a confirmação foram interrompidas. O próximo processamento respondeu à nova entrada. Esses testes não usaram o aparelho nem o WhatsApp real.

## Limites e próxima decisão

As duas chamadas valem para a conclusão de uma escolha quando o autor já redigiu o texto e o auditor o aprovou. A busca de horários, uma leitura sem fala preparada e a recuperação de conflitos ainda podem exigir quatro. A margem de saldo e de prazo continua reservada para recuperação. Nenhuma redução de custo médio, taxa de resolução ou preferência humana pode ser inferida da contagem de chamadas desse trecho. Uma falha de rede na entrega ou queda de processo ainda requer conciliação.

A próxima prova com os dois Lunas, se autorizada, deve medir a frequência do caminho direto entre **todas** as escolhas elegíveis, inclusive as que o modelo deixar sem fala. Registrar resultados por revisão, perdas de contexto, desistências, divergências no CRM, confirmações falsas, interrupções, mensagens adicionais exigidas da cliente e avaliação cega da conversa. Rejeitar regressões de integridade. O resultado de 2/12 é do CP20. O CP22 e o experimento não receberam essa nota.

Manter os limites da [revisão anterior](revisao-cp22.md). A extensão ficou pendente nesta etapa e foi autorizada depois, conforme o registro acima. Amostra B e 237 chamadas finais preservadas. Sem ativação pessoal ou produção, sem mudança de interface. Salon Soft oficial. Para descartar a proposta basta manter o #58. Não há migração nem mudança na instalação.
