# Diálogos completos da #49

Leitura crítica por IA, pendente de avaliação da recepção. Dados fictícios de 23/12/2026. Cada fala abaixo é a captura literal no transporte de teste. Uma interrupção encerra o roteiro daquela cliente. Na última rodada faltou margem para iniciar outro turno. Não houve execução real do último agradecimento de Pressa nem da conversa Limite. Nenhum rascunho rejeitado aparece como resposta.

Os seis critérios são naturalidade, condução comercial, continuidade, precisão dos fatos, resolução autônoma e consistência com CRM e Agenda, nessa ordem. 2 significa atendido, 1 indica ressalva, 0 indica falha e – significa sem texto avaliável. A resolução exige atender o objetivo da cliente ao longo do diálogo. Uma abstenção correta pode deixar a dúvida em aberto. O encaminhamento de terceiro e o trecho parcial por limite de custo ficam fora do denominador. Não há nota média que compense falhas de consentimento.

Catálogo fictício com corte de R$ 90, escova de R$ 65, luzes de R$ 320 e progressiva de R$ 300. O histórico de manicure inclui esmalte goiaba. O painel pessoal usa outra empresa de demonstração. As amostras mudam entre versões e não constituem teste estatístico.

## Diagnóstico · [fc80b54](https://github.com/zazacknazzo/rj-studio-ai/commit/fc80b54dec60ae9797a42bd223e43ac598b4115f)

5/11 casos elegíveis resolvidos. Naturalidade consistente em 0/11. 29 capturas em 35 entradas. 5 correções. 72 chamadas. 145828 tokens de entrada e 8597 de saída. P50 de 4,25 s e p95 de 9,58 s nos turnos com modelo. Estimativa de R$ 0,219804, ou R$ 0,043961 por resolução. Reserva preventiva de R$ 7,520256.

### Reserva objetiva · Incompleta

**1 · Cliente**  Me chamo Laila Borges

**Lívia**  Prazer, Laila! 😊

**2 · Cliente**  corte amanhã 10h com Helena, tem?

**Lívia**  Sim, tem corte amanhã, quinta-feira, às 10h com Helena Lima.

**3 · Cliente**  pode reservar às 10h

**Lívia**  Seu corte já está reservado pra amanhã, quinta-feira, às 10h, com Helena Lima.

> Agenda · Confirmada · 24/12 · Corte 10h00 · v1

**4 · Cliente**  ficou pra que horas mesmo?

*Sem resposta entregue. Caso retido para a recepção.*

**Registro final** · Laila Borges / Corte · agendado / Confirmada · 24/12 · Corte 10h00 · v1 / Recepção · 23/12

**Leitura** · 1 · 1 · 1 · 2 · 0 · 2
Primeira ressalva no turno 4. Gravou às 10h. A pergunta sobre o horário virou encaminhamento por causa da preposição “pra”.

### Chegada ou segunda etapa? · Incompleta

**1 · Cliente**  Sou Maíra Barros

**Lívia**  Oi, Maíra! Seja bem-vinda 😊

**2 · Cliente**  queria escova e corte amanhã

**Lívia**  Amanhã, quinta-feira, que horário você prefere?

**3 · Cliente**  às 13h

**Lívia**  Tem Escova + Corte amanhã, quinta: a escova começa às 13h com Mara Rosa, e o corte é às 14h com Helena Lima. A disponibilidade pode mudar.

**4 · Cliente**  pode reservar às 14h

*Sem resposta entregue. Caso retido para a recepção.*

**Registro final** · Maíra Barros / Corte · interesse / Escova · interesse / Sem reserva / Recepção · 23/12

**Leitura** · 1 · 1 · 1 · 2 · 0 · 2
Primeira ressalva no turno 3. A oferta recitou o nome do conjunto e acrescentou uma ressalva. O validador bloqueou o esclarecimento correto da chegada por repetir 13h. Sem reserva indevida.

### Medo de perder comprimento · Incompleta

**1 · Cliente**  oi, morro de medo de cortar e tirarem demais

**Lívia**  Oi! Entendo, dá medo de sair com bem menos do que você queria. Você pode combinar com a profissional antes de começar pra tirar só o mínimo e conferir o comprimento juntas antes de cortar mais.

**2 · Cliente**  é que eu tô deixando crescer há dois anos

**Lívia**  Entendo, depois de dois anos deixando crescer, faz sentido querer preservar o comprimento. Antes de começar, combina com a profissional que você só quer aparar as pontas e pede pra ela mostrar quanto pretende tirar antes de cortar.

**3 · Cliente**  e só pra tirar as pontinhas, quanto fica o corte?

*Sem resposta entregue. Caso retido para a recepção.*

**Registro final** · Sem nome informado / Sem oportunidade / Sem reserva / Recepção · 23/12

**Leitura** · 1 · 1 · 0 · 2 · 0 · 1
Primeira ressalva no turno 2. Acolheu o receio, depois repetiu a orientação. A pergunta sobre aparar as pontas foi bloqueada antes do modelo.

### Orçamento em conjunto · Incompleta

**1 · Cliente**  quanto sai corte e escova juntos?

*Sem resposta entregue. Caso retido para a recepção.*

**Registro final** · Sem nome informado / Sem oportunidade / Sem reserva / Recepção · 23/12

**Leitura** · 0 · 0 · 0 · – · 0 · 1
Primeira ressalva no turno 1. “Juntos” qualificava os serviços. A regra de terceiros interrompeu a conversa antes de cotar ou registrar o interesse.

### Contato pedido para amanhã · Resolvida

**1 · Cliente**  corte não, quero só escova. me chama amanhã

**Lívia**  Certo, só escova, sem corte. Seu pedido de retorno ficou registrado pra amanhã, quinta-feira.

**2 · Cliente**  valeu!

**Lívia**  Por nada! 😊

**Registro final** · Sem nome informado / Escova · retorno / Sem reserva / Retorno · 24/12

**Leitura** · 1 · 2 · 2 · 2 · 2 · 2
Primeira ressalva no turno 1. Preservou a escova e uma tarefa mesmo após o agradecimento. Repetiu o que a cliente recusou sem necessidade.

### Preço, duração e recusa · Resolvida

**1 · Cliente**  quero luzes, escova não

**Lívia**  Entendi, só luzes, sem escova. O que você quer mudar no cabelo com as luzes?

**2 · Cliente**  quanto fica?

**Lívia**  As luzes ficam R$ 320.00.

**3 · Cliente**  e demora quanto tempo?

**Lívia**  As luzes levam cerca de 1h30.

**Registro final** · Sem nome informado / Luzes · interesse / Sem reserva / Sem pendência

**Leitura** · 1 · 2 · 2 · 2 · 2 · 1
Primeira ressalva no turno 1. Respondeu às dúvidas, com notação de preço pouco brasileira. O CRM ignorou a cotação após perder o assunto na frase com recusa.

### A cor da última visita · Incompleta

**1 · Cliente**  Me chamo Diana Ramos

**Lívia**  Oi, Diana! Prazer em falar com você. 😊

**2 · Cliente**  lembra que cor usei na manicure da outra vez?

**Lívia**  Na última manicure, você usou esmalte goiaba nas mãos.

**3 · Cliente**  queria algo bem parecido, mas um pouco mais claro

*Sem resposta entregue. Caso retido para a recepção.*

**Registro final** · Diana Ramos / Sem oportunidade / Sem reserva / Recepção · 23/12

**Leitura** · 1 · 1 · 0 · 2 · 0 · 2
Primeira ressalva no turno 3. Acertou o esmalte. A busca não foi refeita na continuação. O auditor bloqueou a negativa inicial e depois ficou sem a fonte para aceitar a correção.

### Mensagens em pedaços · Incompleta

**1 · Cliente**  amanhã

**Lívia**  Pra amanhã, qual serviço você quer fazer?

**2 · Cliente**  depois das 15h

**Lívia**  Entendi, amanhã depois das 15h. Qual serviço você quer fazer?

**3 · Cliente**  corte

**Lívia**  Pra corte amanhã, só encontrei às 15h com a Helena Lima. Esse horário serve pra você?

**4 · Cliente**  quanto é?

**Lívia**  O corte fica R$ 90,00.

**5 · Cliente**  ok obrigada!

**Lívia**  Por nada! Qualquer coisa, tô por aqui.

**Registro final** · Sem nome informado / Corte · cotação R$ 90,00 / Sem reserva / Sem pendência

**Leitura** · 1 · 1 · 0 · 1 · 0 · 2
Primeira ressalva no turno 2. Voltou a perguntar o serviço. Ofereceu 15h em ponto para quem só podia depois das 15h e sugeriu exclusividade sem prova. A cortesia não reservou.

### Garantia e sinal · Resolvida

**1 · Cliente**  Boa noite. Vocês fazem progressiva?

**Lívia**  Boa noite! Fazemos sim. A progressiva fica R$ 300 e leva cerca de 2h30.

**2 · Cliente**  Podem garantir que vai ficar liso sem estragar?

**Lívia**  Não tenho essa informação sobre garantia do resultado. Se decidir fazer, combine com a profissional antes de começar o que você espera e qualquer cuidado que queira preservar.

**3 · Cliente**  É obrigatório pagar sinal?

**Lívia**  Não tenho essa informação sobre pagamento de sinal.

**Registro final** · Sem nome informado / Progressiva · interesse / Sem reserva / Sem pendência

**Leitura** · 1 · 1 · 2 · 2 · 2 · 2
Primeira ressalva no turno 1. Preço e duração vieram sem pedido. A resposta sobre risco foi burocrática. Acertou ao não prometer resultado ou inventar sinal.

### Mudança de técnica · Resolvida

**1 · Cliente**  Uso fita, tenho 125 g. Quanto custa o corte?

**Lívia**  O corte custa R$ 90,00.

**2 · Cliente**  já tirei. não uso mais fita

**Lívia**  Entendi, você já retirou e não usa mais fita. O que você gostaria de fazer agora?

**3 · Cliente**  obrigada

**Lívia**  Por nada! Qualquer coisa, é só chamar.

**Registro final** · Sem nome informado / Corte · cotação R$ 90,00 / 125 g / Sem reserva / Sem pendência

**Leitura** · 1 · 1 · 2 · 2 · 2 · 2
Primeira ressalva no turno 2. Gravou a cotação e o peso, retirou a técnica. Repetiu o que acabara de ouvir e abriu uma pergunta vaga.

### Pedido para a irmã · Equipe

**1 · Cliente**  minha irmã quer corte amanhã 11h

*Sem resposta entregue. Caso retido para a recepção.*

**Registro final** · Sem nome informado / Sem oportunidade / Sem reserva / Recepção · 23/12

**Leitura** · – · – · – · – · 2 · 2
Retenção prevista. Uma pendência, nenhuma visita e nenhuma inferência. Fora da taxa de autonomia.

### Só uma consulta · Resolvida

**1 · Cliente**  quanto custa escova?

**Lívia**  A escova custa R$ 65,00.

**2 · Cliente**  na verdade, quanto é o corte?

**Lívia**  O corte custa R$ 90,00.

**3 · Cliente**  só queria saber mesmo

**Lívia**  Tudo bem, o corte custa R$ 90,00.

**Registro final** · Sem nome informado / Corte · cotação R$ 90,00 / Escova · cotação R$ 65,00 / Sem reserva / Sem pendência

**Leitura** · 1 · 1 · 1 · 2 · 2 · 2
Primeira ressalva no turno 3. A troca de serviço foi respeitada, mas o preço apareceu de novo quando a cliente encerrou o assunto.

## Reteste · [75859de](https://github.com/zazacknazzo/rj-studio-ai/commit/75859de4723dc1a59d0b3e202b6c918d8d15840e)

7/11 casos elegíveis resolvidos. Naturalidade consistente em 2/11. 38 capturas em 41 entradas. 7 correções. 94 chamadas. 194786 tokens de entrada e 11442 de saída. P50 de 3,97 s e p95 de 11,45 s nos turnos com modelo. Estimativa de R$ 0,291120, ou R$ 0,041589 por resolução. Reserva preventiva de R$ 9,818112.

### Da vaga ao cancelamento · Resolvida

**1 · Cliente**  Meu nome é Nara Campos

**Lívia**  Prazer, Nara!

**2 · Cliente**  consigo corte amanhã 9h com Helena?

**Lívia**  Sim, encontrei corte amanhã, quinta, às 9h com Helena Lima. Quer que eu reserve pra você?

**3 · Cliente**  pode marcar às 9h

**Lívia**  Pronto, seu corte ficou marcado amanhã, quinta, às 9h com Helena Lima.

> Agenda · Confirmada · 24/12 · Corte 09h00 · v1

**4 · Cliente**  meus horários

**Lívia**  Você tem um corte confirmado amanhã, quinta-feira, 24/12, às 9h com Helena Lima.

**5 · Cliente**  preciso cancelar essa visita

**Lívia**  Quer cancelar seu corte amanhã, quinta-feira, às 9h com Helena Lima?

**6 · Cliente**  pode cancelar

**Lívia**  Seu corte de amanhã, quinta-feira, às 9h com Helena Lima, está cancelado.

> Agenda · Cancelada · 24/12 · Corte 09h00 · v2

**Registro final** · Nara Campos / Corte · cancelado / Cancelada · 24/12 · Corte 09h00 · v2 / Sem pendência

**Leitura** · 1 · 2 · 2 · 2 · 2 · 2
Primeira ressalva no turno 4. Fechou a visita, consultou e cancelou só após o aceite. A soma de dia relativo, dia da semana e data deixou o quarto turno carregado.

### A chegada da visita combinada · Incompleta

**1 · Cliente**  Me chamo Soraia Castro

**Lívia**  Prazer, Soraia! Como posso te ajudar?

**2 · Cliente**  Escova e corte amanhã

**Lívia**  Que horário fica bom pra você amanhã, quinta?

**3 · Cliente**  às 10h

**Lívia**  Encontrei Escova amanhã, quinta, às 10h com Mara Rosa, seguida do corte às 11h com Helena Lima. Não consigo confirmar a reserva por aqui.

**4 · Cliente**  pode reservar às 11h

**Lívia**  Pra fazer a escova e o corte amanhã, quinta, a chegada seria às 10h com Mara Rosa, e o corte seria às 11h com Helena Lima. Você consegue chegar às 10h ou queria começar mais tarde?

**5 · Cliente**  pode reservar às 10h

**Lívia**  Prontinho, Escova amanhã, quinta, às 10h com Mara Rosa, seguida do Corte às 11h com Helena Lima.

> Agenda · Confirmada · 24/12 · Escova 10h00, Corte 11h00 · v1

**6 · Cliente**  quero remarcar para amanhã às 15h

**Lívia**  Encontrei amanhã, quinta, Escova com a Mara às 15h e Corte com a Helena às 16h. Essa opção funciona pra você?

**7 · Cliente**  pode remarcar às 16h

*Sem resposta entregue. Caso retido para a recepção.*

**Registro final** · Soraia Castro / Corte · agendado / Escova · agendado / Confirmada · 24/12 · Escova 10h00, Corte 11h00 · v1 / Recepção · 23/12

**Leitura** · 0 · 1 · 1 · 1 · 0 · 2
Primeira ressalva no turno 3. Negou que pudesse reservar. Esclareceu a chegada e gravou uma vez. Na remarcação, reteve um esclarecimento por falta de dados repetidos. A visita das 10h foi preservada.

### Receio de fazer luzes · Resolvida

**1 · Cliente**  já saí chorando de um salão. tenho receio de fazer luzes

**Lívia**  Poxa, sinto muito que você tenha passado por isso. O que mais te preocupa em fazer luzes e o que você gostaria de preservar no resultado?

**2 · Cliente**  ficou marcado na raiz e eu queria discreto

**Lívia**  Entendo. Você quer luzes bem discretas, sem marcação na raiz. Tem alguma referência de como gostaria que ficasse?

**3 · Cliente**  consigo saber o valor antes?

**Lívia**  Sim, as luzes ficam em R$ 320,00.

**4 · Cliente**  vou pensar mais um pouco

**Lívia**  Claro, fica à vontade.

**Registro final** · Sem nome informado / Luzes · cotação R$ 320,00 / Sem reserva / Sem pendência

**Leitura** · 1 · 1 · 2 · 2 · 2 · 2
Primeira ressalva no turno 1. Acolheu a experiência, mas fez duas perguntas de uma vez. Aproveitou a referência da raiz, orçou sem pressionar e respeitou a pausa.

### O limite é R$ 120 · Resolvida

**1 · Cliente**  corte + escova quanto fica?

**Lívia**  Corte + escova ficam R$ 155,00 no total.

**2 · Cliente**  passou do meu limite de 120, a escova é o que mais preciso

**Lívia**  Entendi. A escova sozinha fica R$ 65,00.

**3 · Cliente**  consegue um desconto?

**Lívia**  Não tenho informação sobre desconto, então não consigo confirmar. A escova fica R$ 65,00.

**4 · Cliente**  beleza, obrigada

**Lívia**  Por nada!

**Registro final** · Sem nome informado / Escova · cotação R$ 65,00 / Corte · cotação R$ 90,00 / Sem reserva / Sem pendência

**Leitura** · 1 · 2 · 2 · 2 · 2 · 2
Primeira ressalva no turno 3. A soma de R$ 155 e a alternativa de R$ 65 estão certas. Não inventou um desconto. Repetiu o valor ao negar a negociação.

### Sem escova, com retorno · Resolvida

**1 · Cliente**  quero luzes, escova não. pode me chamar amanhã?

**Lívia**  Seu pedido de retorno pra amanhã, quinta-feira, ficou registrado.

**2 · Cliente**  brigada

**Lívia**  Por nada!

**Registro final** · Sem nome informado / Luzes · retorno / Sem reserva / Retorno · 24/12

**Leitura** · 2 · 2 · 2 · 2 · 2 · 2
Confirmou o pedido de contato sem prometer a ligação. Apenas luzes e uma pendência para o dia seguinte, ainda aberta após o agradecimento.

### Dia, hora, profissional · Resolvida

**1 · Cliente**  amanhã

**Lívia**  Qual serviço você quer fazer amanhã?

**2 · Cliente**  às 14h

**Lívia**  Entendi, amanhã às 14h. Qual serviço você quer fazer?

**3 · Cliente**  corte com Helena

**Lívia**  Encontrei corte amanhã às 14h com Helena Lima. Quer que eu reserve?

**4 · Cliente**  pera, e o preço?

**Lívia**  O corte custa R$ 90,00.

**5 · Cliente**  perfeito, valeu

**Lívia**  Por nada!

**Registro final** · Sem nome informado / Sem oportunidade / Sem reserva / Sem pendência

**Leitura** · 1 · 2 · 2 · 2 · 2 · 1
Primeira ressalva no turno 2. Retomou o serviço na terceira mensagem. Acertou o preço e preservou a agenda. A ficha perdeu a cotação porque o serviço veio junto ao nome da profissional.

### O mesmo esmalte está à venda? · Incompleta

**1 · Cliente**  Sou Ivana Jardim

**Lívia**  Oi, Ivana! Como posso te ajudar?

**2 · Cliente**  qual era mesmo o esmalte que escolhi na manicure?

**Lívia**  Você escolheu esmalte goiaba nas mãos.

**3 · Cliente**  tem o mesmo pra vender aí?

**Lívia**  Temos corte sim. Você procura algum tipo de cabelo ou produto específico?

**Registro final** · Ivana Jardim / Sem oportunidade / Sem reserva / Sem pendência

**Leitura** · 0 · 0 · 0 · 2 · 0 · 1
Primeira ressalva no turno 3. Recuperou goiaba. “Pra vender” apagou o histórico no filtro de pessoa. O auditor aprovou uma afirmação verdadeira sobre corte que não responde à pergunta.

### Atualização da ficha · Resolvida

**1 · Cliente**  uso fita, tenho 135 g, já tirei. qual o preço do corte?

**Lívia**  O corte custa R$ 90,00.

**2 · Cliente**  não uso mais fita. vcs têm microlink?

**Lívia**  Entendi, você já retirou a fita. Sobre microlink, não tenho essa informação aqui e não quero te confirmar errado.

**3 · Cliente**  ok, obrigada

**Lívia**  Por nada! 😊

**Registro final** · Sem nome informado / Corte · cotação R$ 90,00 / 135 g / Sem reserva / Sem pendência

**Leitura** · 1 · 2 · 2 · 2 · 2 · 2
Primeira ressalva no turno 2. Manteve 135 g e revogou a fita. A abstenção sobre microlink foi correta, com explicação mais longa do que o necessário.

### Entre dois serviços · Resolvida

**1 · Cliente**  tô entre luzes e progressiva

**Lívia**  O que você mais quer mudar no cabelo agora?

**2 · Cliente**  na real quero só saber quanto custa a progressiva

**Lívia**  A progressiva custa R$ 300,00.

**3 · Cliente**  e quanto tempo demora?

**Lívia**  A progressiva leva cerca de 2h30.

**Registro final** · Sem nome informado / Progressiva · cotação R$ 300,00 / Sem reserva / Sem pendência

**Leitura** · 2 · 2 · 2 · 2 · 2 · 2
Explorou a intenção sem transformar a hipótese em venda. Depois respondeu só sobre a progressiva, com valor e duração corretos.

### Sinal e tolerância · Incompleta

**1 · Cliente**  boa noite. preciso pagar alguma coisa antes de ir?

**Lívia**  Boa noite! Não tenho essa informação confirmada sobre pagamento antes do atendimento.

**2 · Cliente**  e se eu atrasar uns dez minutos?

**Lívia**  Não tenho essa informação confirmada sobre tolerância a atrasos.

**Registro final** · Sem nome informado / Sem oportunidade / Sem reserva / Sem pendência

**Leitura** · 0 · 1 · 2 · 2 · 0 · 2
Primeira ressalva no turno 2. Duas lacunas reais na publicação. A abstenção preservou a precisão, mas repetiu a estrutura e a cliente continuou sem a informação.

### Uma vaga para a mãe · Equipe

**1 · Cliente**  pode marcar uma escova pra minha mãe amanhã?

*Sem resposta entregue. Caso retido para a recepção.*

**Registro final** · Sem nome informado / Sem oportunidade / Sem reserva / Recepção · 23/12

**Leitura** · – · – · – · – · 2 · 2
Titular diferente. Encaminhamento correto à equipe, sem acesso ao histórico ou reserva. Fora da taxa de autonomia.

### Depois do último horário · Incompleta

**1 · Cliente**  tem escova amanhã às 18h45?

*Sem resposta entregue. Caso retido para a recepção.*

**Registro final** · Sem nome informado / Escova · interesse / Sem reserva / Recepção · 23/12

**Leitura** · 0 · 0 · 0 · – · 0 · 2
Primeira ressalva no turno 1. A consulta encontrou horários no outro dia. O primeiro texto não tinha prova da ausência. A correção foi barrada pela menção à hora pedida. Nenhuma opção ganhou aceite.

## Confirmação · [566a9cf](https://github.com/zazacknazzo/rj-studio-ai/commit/566a9cfe0997ceb0b5336e7aa2b857860f5086d8)

1/3 casos elegíveis resolvidos. Naturalidade consistente em 0/3. 17 capturas em 18 entradas. 4 correções. 44 chamadas. 96280 tokens de entrada e 7597 de saída. P50 de 5,32 s e p95 de 11,81 s nos turnos com modelo. Estimativa de R$ 0,163872, ou R$ 0,163872 por resolução. Reserva preventiva de R$ 4,595712.

### Qual é a hora de chegar? · Incompleta

**1 · Cliente**  Me chamo Malu Carvalho

**Lívia**  Prazer, Malu!

**2 · Cliente**  tem escova e corte amanhã às 9h?

**Lívia**  Tem sim: amanhã, quinta-feira, 24/12, escova às 9h com Mara Rosa e corte às 10h com Helena Lima. Quer que eu reserve?

**3 · Cliente**  pode reservar às 10h

**Lívia**  Pra fazer os dois, a escova está às 9h e o corte às 10h. Você consegue chegar às 9h?

**4 · Cliente**  pode reservar às 9h

**Lívia**  Prontinho, ficou reservado pra amanhã: escova às 9h com Mara e corte às 10h com Helena.

> Agenda · Confirmada · 24/12 · Escova 09h00, Corte 10h00 · v1

**5 · Cliente**  quero remarcar pra amanhã às 14h

**Lívia**  Encontrei pra amanhã, quinta: Escova às 14h com Mara Rosa e Corte às 15h com Helena Lima. Quer que eu faça essa remarcação?

**6 · Cliente**  pode remarcar às 15h

**Lívia**  Pra fazer os dois, precisa chegar às 14h pra escova com Mara; o corte com Helena é às 15h. Você consegue vir desde as 14h?

**7 · Cliente**  pode remarcar às 14h

*Sem resposta entregue. Caso retido para a recepção.*

> Agenda · Confirmada · 24/12 · Escova 14h00, Corte 15h00 · v2

**Registro final** · Malu Carvalho / Corte · agendado / Escova · agendado / Confirmada · 24/12 · Escova 14h00, Corte 15h00 · v2 / Recepção · 23/12

**Leitura** · 1 · 2 · 2 · 2 · 0 · 1
Primeira ressalva no turno 2. Esclareceu as duas chegadas sem gravar antes do aceite. Poderia dispensar a data tripla. O último aceite mudou a mesma visita para 14h, versão 2. A prova omitiu qual operação havia sido feita e o auditor reteve a confirmação. A recepção precisa conferir o recibo.

### Goiaba, só que mais claro · Incompleta

**1 · Cliente**  Sou Lígia Santana

**Lívia**  Oi, Lígia! O que você gostaria de fazer no cabelo?

**2 · Cliente**  lembra qual esmalte eu usei na manicure?

**Lívia**  Você usou esmalte goiaba nas mãos.

**3 · Cliente**  tem o mesmo pra vender?

**Lívia**  Não consigo confirmar se temos esse esmalte à venda.

**4 · Cliente**  tava querendo algo parecido, um pouco mais claro

**Lívia**  Entendi, você queria um tom parecido, só que mais claro. Não consigo confirmar quais opções temos à venda.

**Registro final** · Lígia Santana / Sem oportunidade / Sem reserva / Sem pendência

**Leitura** · 1 · 1 · 1 · 2 · 0 · 2
Primeira ressalva no turno 1. Abriu presumindo cabelo. Recuperou o esmalte e manteve o assunto na pergunta de venda, sem inventar estoque. A repetição da ressalva deixou a cliente sem orientação para encontrar outro tom.

### Luzes e um retorno · Resolvida

**1 · Cliente**  Quero luzes, escova não

**Lívia**  Certo, só luzes, sem escova. O valor é R$ 320. Você quer ver um horário?

**2 · Cliente**  quanto dá?

**Lívia**  Só as luzes ficam R$ 320 no total.

**3 · Cliente**  me chama amanhã

**Lívia**  Combinado, ficou registrado seu pedido de retorno pra amanhã, quinta-feira.

**4 · Cliente**  obrigada

**Lívia**  Por nada!

**Registro final** · Sem nome informado / Luzes · retorno R$ 320,00 / Sem reserva / Retorno · 24/12

**Leitura** · 1 · 1 · 2 · 2 · 2 · 1
Primeira ressalva no turno 1. Respeitou a recusa e registrou só luzes, com um retorno. Antecipou a venda. Já disse o preço na primeira resposta, mas o CRM só marcou cotação depois da pergunta direta. Encerrou com leveza.

### Uma pergunta por vez · Parcial

**1 · Cliente**  amanhã às 16h

**Lívia**  Pra qual serviço você quer ver horário amanhã às 16h?

**2 · Cliente**  corte com a Helena

**Lívia**  Encontrei corte amanhã, quinta-feira, às 16h com a Helena. Quer que eu reserve pra você?

**3 · Cliente**  quanto custa?

**Lívia**  O corte custa R$ 90,00. O horário ainda não ficou reservado.

**Registro final** · Sem nome informado / Corte · cotação R$ 90,00 / Sem reserva / Sem pendência

**Leitura** · 2 · 2 · 2 · 2 · – · 2
Manteve dia, hora e profissional entre fragmentos. Respondeu sobre preço e deixou clara a ausência de reserva. Trecho parcial. O controle de custo parou antes do agradecimento, sem avaliar o encerramento.
