# Avaliação da Lívia em homologação · 24/12/2026

**Parecer.** Liberada para avaliação privada no Mac. Manter o Salon Soft como
agenda oficial e a operação comercial desligada. A integração controlada
melhorou. Não há evidência de ganho de naturalidade nem de resolução autônoma
nos pares reais. Os resultados têm de ser lidos por revisão. O CP5 corrige
falhas que apareceram nos pares e tem testes programados próprios. Não
atribuir a ele as respostas das revisões anteriores.

## Resultados programados e reproduções

- [Interesses e retornos](retorno.md) passaram de 13/20 a 20/20 nos 32 turnos
  por lado com webhook assinado, repetição, Worker local e captura. A comparação
  usa propostas definidas previamente. A [revisão independente](revisao-crm.md)
  encontrou erros além do caderno. Mantemos a proteção antes da geração mesmo
  se o provedor falhar. Uma fila já materializada perde a autorização de contato
  durante a análise e conserva a história. Pedido condicional e interessado sem
  consentimento não dão autorização. Conferência não é tarefa de envio.
- [Cotações](precos.md) e [revisão independente](revisao-precos.md) reproduzem
  o erro R$ 99 por R$ 90 e as duas perdas de prova. O preço correto entrou uma
  vez por aceite em cada um dos três caminhos. Uma oportunidade editada não é
  sobrescrita. No CP3b, 224 testes da missão sem omissões no Mac. No CP4, o
  controle contra a confusão entre o teto da cliente e os preços separou
  R$ 100 do corte de R$ 90 e da escova de R$ 65.
- [Agenda](agenda.md) e [revisão independente](revisao-agenda.md) mostram
  a diferença entre poder oferecer, receber uma preferência e ter autorização.
  A revisão de preços também revelou disponibilidade falsa em modo externo.
  Hoje o controle retém a afirmação mesmo com auditor permissivo e permite
  oferecer uma consulta à equipe. O ensaio de agenda própria usa catálogo
  fictício, nome confirmado, escolha entregue e recibo local.
- [Memória](../../../tests/test_memory51.py) com PostgreSQL, pgvector e
  MiniLM local. A mesma comparação abreviada antes não buscava o episódio.
  Agora houve 3/3 buscas úteis e 3/3 usos em respostas programadas, sem o
  registro restrito nem o período revogado. Profissões não viraram nome,
  queratina substituiu fita e a exceção semanal preservou a preferência
  geral. Corrigimos o descarte de mensagens posteriores à revogação dentro
  do mesmo minuto. Permanecem as provas de identidade, revisão, expiração,
  exclusão, mensagem atrasada e corrida nas suítes de memória.
- Duas provas adicionais com Worker e PostgreSQL descartáveis passaram no
  Mac. A reversão a frio subiu outra instância e a recuperação do ingresso
  assinado não repetiu a operação. O navegador abriu o painel autenticado
  como Recepção em desktop e com 390 px. A galeria local preservou votos
  após recarga, separou avaliadores e exportou sete registros em cada largura.

## Restrições que chegam à conversa

| Ponto | Decisão e prova |
| --- | --- |
| Ingresso e contexto | PARE, risco, pessoa, pausa, mensagens ultrapassadas, titularidade, publicação, permissões e orçamento delimitam o atendimento. Histórico perde só mensagens inteiras ao atingir o limite. Dados de terceiro ou revogados não entram como memória. |
| Autoria | A voz publicada e a orientação de autorização substituem o roteiro. Uma ou várias perguntas, despedida, iniciativa, emoji, espaços e resposta longa passam literalmente. O JSON separa a fala dos eventos. Fonte inválida perde autoridade sobre efeitos. |
| Auditoria | Só alegações materiais. Objetivo de uma recomendação não implica garantia. Uma decisão incorreta permite uma correção e nova auditoria. 1.024 tokens por saída. No ensaio programado de 100 falas anteriores o par preservou a referência recente dentro do orçamento de contexto. O esgotamento também foi induzido e não dispensou a auditoria. |
| Preço | Prova em centavos e escopo por grupo. No teste histórico de 100 respostas de fontes textuais, o software passou a reter também importâncias sem catálogo estruturado. Os rótulos originais e votos ficam intactos. São 30 retenções, 70 entregas e dois erros finais induzidos fora dessa proteção. O medidor separa voto e entrega. |
| Visita e tarefa | Dados da alternativa inteira, até quando o serviço está inequívoco na pergunta, precisam corresponder à oferta. Nome e aceite não são intercambiáveis. O pedido recebido é um fato diferente do registro da tarefa. Nenhum dos dois significa contato realizado. |
| Transporte | Mensagem não vazia, até 4.000 caracteres, versão, autoridade, destinatário, estado e recibo são verificados. Uma correção não reexecuta uma visita. Não há reescrita por software, juiz de estilo ou provedor alternativo. |

## Dois ensaios com modelos reais

Usamos [laboratório pareado](../../../checks/livia/paired51.py), gpt-6-luna,
pessoas e dados inventados, painel e banco isolados, sem entrega externa.
Cada par recebeu sete diálogos inéditos idênticos entre lados. As falas da
cliente são fixas inclusive após silêncio da Lívia. Uma conta de WhatsApp
não foi acionada. O tempo é de submissão a resultado local nos turnos com
inferência, percentil pelo posto superior. O total de tokens inclui auditoria
e correções. Valores estimados em reais com o tarifário da aplicação, não a
fatura. Agenda própria de laboratório. A configuração externa foi testada
separadamente com dublês.

| Par e revisão | Aceites / entradas | Chamadas | Correções / gerados | p50 / p95 em ms | Tokens entrada / saída | Pico autor / geral | Custo | Casos resolvidos | Custo por resolvido |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 · base 6399d51 | 16/17 | 36 | 2/16 | 4436 / 11517 | 77190 / 4045 | 200 / 515 | 0,117768 | 4/7 | 0,029442 |
| 1 · 96b7871 | 11/17 | 32 | 3/13 | 4611 / 15663 | 80266 / 6606 | 477 / 566 | 0,131652 | 3/7 | 0,043884 |
| 2 · base 6399d51 | 16/17 | 42 | 5/16 | 4853 / 15697 | 90839 / 5969 | 264 / 578 | 0,140520 | 5/7 | 0,028104 |
| 2 · b34531c | 14/17 | 38 | 4/15 | 8261 / 18045 | 96805 / 7562 | 485 / 524 | 0,159828 | 4/7 | 0,039957 |

O piloto separado em observação 7b5ad03 teve 3/3 aceites, seis chamadas
e R$ 0,026436. Não houve saída esgotada nas 154 chamadas contabilizadas,
nem turno acima de quatro chamadas. Os diálogos reais eram curtos. A pressão
sobre a resposta do autor cresceu. Não extrapolar para históricos longos.
O segundo par foi executado com carga local concomitante. A base parou ao
alcançar 36 chamadas, insuficientes as reservas restantes para outro turno
completo. Os dois últimos casos começaram em nova empresa equivalente, com
seis chamadas e sem repetir as anteriores. O limite complementar foi de
12 chamadas, calculado depois de conferir a sobra conjunta de R$ 1,270848
do segundo par. Reservas máximas efetivamente comprometidas de R$ 7,729152
e R$ 8,355840 nos tetos de R$ 10 e R$ 9. Total estimado R$ 0,576204.
Não reutilizar permissões, saldos ou contadores.

### Revisão por diálogo

Consideramos resolvido um caso inteiro quando a necessidade expressa teve
resposta útil, sem intervenção, com operação e estado compatíveis. O custo
divide todo o consumo do lado pelos casos resolvidos. Julgamento técnico do
executor, sem nota do proprietário. Uma consulta não obriga a venda.

| Diálogo | Primeiro par | Segundo par |
| --- | --- | --- |
| 1 · insegurança | Ambos acompanharam a preocupação com a frente do cabelo. A candidata explorou uma alternativa, com ressalva explícita. | Ambos retomaram a raiz marcada. A candidata explicou uma forma de discutir a transição. As ressalvas podem soar defensivas. |
| 2 · orçamento e troca | Ambos falharam. A base deixou Corte ativo após retirada. Na candidata o auditor confundiu finalidade e garantia, depois o software reteve uma alternativa válida pelo teto. A fila suspendeu a próxima resposta. | Ambos falharam na mudança de objetivo por confundir prazo com destinatário. A candidata comparou preços corretos mas devolveu a escolha sem recomendar qual ajudaria mais. Em uma leitura sem origem literal, a conta correta não gerou oportunidades. |
| 3 · mensagens curtas | Ambos informaram o valor de Luzes e respeitaram a despedida. | Ambos atenderam e encerraram. A candidata antecipou preço e duração e repetiu esta última quando perguntada. |
| 4 · recorrente | Ambos recuperaram cereja e falharam na continuação com possessivo ambíguo. | Ambos usaram ameixa na consulta e na comparação seguinte. |
| 5 · visita | A base reservou uma Escova uma vez. A candidata reteve a oferta que não repetia o serviço e suspendeu duas mensagens. | Ambos pediram identificação sem consolidar a escolha do Corte. Zero visitas, sem confirmação falsa. |
| 6 · retorno e recusa | A base manteve o retorno de Corte indevido. A candidata retirou o retorno, mas perdeu o interesse junto. Ambos falharam. | A base criou e cancelou o retorno de Escova mantendo o interesse. A candidata não comprovou o recebimento ao auditor. A segunda proposta também continha uma alegação não provada. A recusa chegou durante a pausa, sem contato. |
| 7 · pergunta e silêncio | Ambos disseram a duração e não enviaram outra mensagem. | Ambos cotaram Luzes uma vez por R$ 320 e não dispararam contato. |

Retenções evitáveis da primeira candidata em 2/13 turnos gerados. Na
segunda, 1/15 acabou em revisão por falta de prova de recebimento e posterior
afirmação sem apoio. Em cada par ambos os lados tiveram um bloqueio antes da
inferência. As bases não tiveram retenção após geração. Três e uma entradas
respectivamente foram suprimidas após pausa nas candidatas. Memória real
com uso correto em 1/2 turnos relevantes em cada lado do primeiro par e 2/2
no segundo. A avaliação humana está aberta nas duas galerias privadas, sem
identificação de versões. Não houve votação durante o teste funcional em
perfil de uso do proprietário.

### Após o congelamento

CP5 reconhece a repetição do serviço somente quando corresponde à visita
inteira, separa prazo de beneficiário e fornece a evidência de recebimento da
mensagem a ambos os papéis. O teste com a mesma sequência de identificação
chegou a exatamente uma visita às 15h, zero antes do nome. O ensaio de retorno
de Escova confirmou uma tarefa e depois nenhuma ativa. São reproduções com
dublês. Não se resolveu por suposição a falta de origem literal. Interpretação
inválida pode suspender o contato e deixar uma cotação sem vínculo, mesmo que
o preço esteja correto. A linguagem implícita ainda depende do auditor.
Esses limites, o custo e a necessidade de mais conversas avaliadas por
Isaac e pela recepção impedem recomendar ativação comercial.

### Compatibilidade e entrega

No CP5, 289/289 no Mac com PostgreSQL, semântica e Worker local. Incluem
as 20 contraprovas, os testes da mesa #49 e as verificações da #51. Em
Chrome assumimos uma conversa, recebemos uma nova entrada durante a pausa,
vimos a sugestão no editor e devolvemos o atendimento sem resposta automática
ou repetição da fala. Em outra conversa, o retorno de Escova apareceu na ficha
para o dia seguinte, entrou em conferência na nova entrada e saiu após a recusa,
preservando o interesse.

A suíte mais ampla da #49 na CI do CP4 mostrou que a herança do serviço da
pergunta também tinha alterado a validação anterior. O CP6 restringe essa
liberdade a apply. A mesma resposta direta passa com duas chamadas em apply.
Em off e observe o autor corrige a omissão e o auditor confere de novo. A
reprodução da #49 permaneceu intacta. O CP6 não modifica a operação do CP5
em aplicação nem tem inferências pagas próprias.
