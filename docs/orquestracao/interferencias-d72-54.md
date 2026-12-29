# Lívia · Investigação de bloqueios em código

29 de dezembro de 2026 · [Revisão 3da5422](https://github.com/zazacknazzo/rj-studio-ai/commit/3da5422274f2858a819af78eff24710e872e5fa4)

Três agentes, em modo de leitura, identificaram 16 limitações com situações simuladas. Onze têm correção verificada localmente, cinco seguem abertas. As ligações para o código citam a versão da investigação ou o teste da mudança. As simulações isolam a causa e não estimam frequência em produção.

## Cinco limitações abertas

### 1. Horário indisponível

“Não encontrei às 13h” pode travar se houver uma alternativa, mesmo que a cliente só aceite 13h. “Tenho 14h em 08/01” pode herdar a data da frase anterior.

Uma resposta sem oferta perde o direito de citar a hora da busca. A ordem de data e hora pode juntar trechos de dias distintos. Conferir o pedido indisponível e a alternativa separadamente, inclusive quando a cliente recusou alternativas. Não inferir falta de vaga de uma lista parcial. [slot_proof.py, linha 1140](https://github.com/zazacknazzo/rj-studio-ai/blob/b6986d3c7b2b8db64f9a39e53ebd1d94e0e65396/src/rj_studio_ai/livia_pg/slot_proof.py#L1140) e [slot_proof.py, linha 622](https://github.com/zazacknazzo/rj-studio-ai/blob/b6986d3c7b2b8db64f9a39e53ebd1d94e0e65396/src/rj_studio_ai/livia_pg/slot_proof.py#L622).

### 2. A ordem dos serviços

A cliente pede para cancelar a visita inteira de “escova e corte”. A mesma visita está na Agenda como “corte e escova”.

Os dois Lunas identificaram a mesma visita, data e serviços. A [conferência da visita](https://github.com/zazacknazzo/rj-studio-ai/blob/b6986d3c7b2b8db64f9a39e53ebd1d94e0e65396/src/rj_studio_ai/livia_pg/cancel_visit.py#L117) recusou a troca de ordem. O teste de correção deve aceitar as duas ordens para uma visita inteira inequívoca, sem perder a quantidade de cada serviço. Preservar as verificações próprias da retirada de só uma etapa e a ordem de execução na Agenda.


### 3. Duas chamadas a mais

Mesmo com a resposta pronta e revisada, a reserva pode ser bloqueada perto do limite de chamadas.

Um terceiro caso envolve a [gravação](https://github.com/zazacknazzo/rj-studio-ai/blob/b6986d3c7b2b8db64f9a39e53ebd1d94e0e65396/src/rj_studio_ai/livia_pg/agenda52.py#L1338) e a [conferência de orçamento](https://github.com/zazacknazzo/rj-studio-ai/blob/b6986d3c7b2b8db64f9a39e53ebd1d94e0e65396/src/rj_studio_ai/livia_pg/desk.py#L140). Com teto de 100 chamadas, a checagem isolada passa com 98 reservadas e bloqueia com 99. Quando a redação corrigida já passou pela última auditoria e falta só o recibo, o fluxo não tem outra dupla de chamadas. Testar esse caminho separadamente dos casos que ainda exigem redação. Manter a sessão ativa, todos os limites de gasto e a checagem de mensagem nova. Este teste não estabelece a causa de um travamento passado no WhatsApp.

### 4. Consulta sem retorno

A cliente pede que perguntem o preço à equipe e avisa que ela mesma voltará para saber. O pedido técnico pode travar.

O código combina a consulta interna com a recusa de contato. Separar os dois consentimentos e comprovar a criação da tarefa. A recusa continua impedindo avisos externos. [team_review.py, linha 35](https://github.com/zazacknazzo/rj-studio-ai/blob/b6986d3c7b2b8db64f9a39e53ebd1d94e0e65396/src/rj_studio_ai/livia_pg/team_review.py#L35).

### 5. Horas por extenso

“Às quatorze horas” e “dura uma hora” travam onde “14h” e “1h” passam.

A verificação interrompe a resposta antes da classificação. Encaminhar menções inequívocas ao revisor e cotejar hora e duração com as fontes. Manter bloqueio se o valor for ambíguo. [slot_proof.py, linha 61](https://github.com/zazacknazzo/rj-studio-ai/blob/b6986d3c7b2b8db64f9a39e53ebd1d94e0e65396/src/rj_studio_ai/livia_pg/slot_proof.py#L61) e [slot_proof.py, linha 1149](https://github.com/zazacknazzo/rj-studio-ai/blob/b6986d3c7b2b8db64f9a39e53ebd1d94e0e65396/src/rj_studio_ai/livia_pg/slot_proof.py#L1149).

## Onze correções com testes locais

### 6. Uma opção entre várias

Depois de oferecer dois horários, a Lívia consegue falar da saída de um deles quando a cliente identifica a vaga.

A escolha precisa ser única na lista anterior e a saída deve corresponder àquela visita. Uma hora de término isolada não basta para identificar a opção. [Conferir teste](https://github.com/zazacknazzo/rj-studio-ai/blob/3da5422274f2858a819af78eff24710e872e5fa4/tests/test_luna_phrasing72.py).

### 7. Uma vaga citada duas vezes

A Lívia pode se referir à mesma chegada ao oferecer e ao perguntar se a cliente quer reservar.

O sistema verifica cada menção, sem criar outra vaga. Uma pergunta posterior sem hora, como “ou prefere outro dia?”, deixa de cancelar a oferta. [Conferir teste](https://github.com/zazacknazzo/rj-studio-ai/blob/3da5422274f2858a819af78eff24710e872e5fa4/tests/test_luna_phrasing72.py).

### 8. A prova em outro campo

O segundo Luna pode apontar a prova da escolha na revisão da própria operação, sem repeti-la no parecer geral.

A autorização continua vinculada à mensagem atual e à escolha entregue. A nova redação passa por revisão independente antes de qualquer gravação. [Conferir teste](https://github.com/zazacknazzo/rj-studio-ai/blob/3da5422274f2858a819af78eff24710e872e5fa4/tests/test_luna_choice72.py).

### 9. Uma pergunta pelo nome

A Lívia consegue corrigir o texto depois de pedir o nome sem precisar repetir a hora só para manter a opção.

A vaga identificada precisa ser a mesma opção única que ficou aguardando o nome. Uma oferta antiga por si só não autoriza a gravação. [Conferir teste](https://github.com/zazacknazzo/rj-studio-ai/blob/3da5422274f2858a819af78eff24710e872e5fa4/tests/test_luna_choice72.py).

### 10. Duas visitas em datas diferentes

O segundo Luna pode distinguir a visita anterior da nova em qualquer ordem.

Cada horário tem de pertencer à visita correta. [slot_proof.py, linha 607](https://github.com/zazacknazzo/rj-studio-ai/blob/b6986d3c7b2b8db64f9a39e53ebd1d94e0e65396/src/rj_studio_ai/livia_pg/slot_proof.py#L607).

### 11. Horário preenchido pelo sistema

O lembrete de visita mantida aceita a hora preenchida quando a mensagem revisada e a expansão são idênticas.

A hora deve corresponder à reserva autorizada. [visit_summary.py, linha 294](https://github.com/zazacknazzo/rj-studio-ai/blob/b6986d3c7b2b8db64f9a39e53ebd1d94e0e65396/src/rj_studio_ai/livia_pg/visit_summary.py#L294).

### 12. Visita mantida sem repetir a ficha

A Lívia pode mencionar só que a visita anterior continua marcada, com ou sem hora da nova. Pode informar também a saída da nova se a cliente a pediu.

O revisor confere a continuidade e a nova autorização separadamente. Nenhuma saída espontânea foi liberada. [visit_summary.py, linha 312](https://github.com/zazacknazzo/rj-studio-ai/blob/b6986d3c7b2b8db64f9a39e53ebd1d94e0e65396/src/rj_studio_ai/livia_pg/visit_summary.py#L312).

### 13. Valor em reais

A conversão para leitura deixou de aparecer no menu de provas que o próprio sistema recusava.

A fonte continua sendo o cálculo em centavos. [dialogue.py, linha 1701](https://github.com/zazacknazzo/rj-studio-ai/blob/b6986d3c7b2b8db64f9a39e53ebd1d94e0e65396/src/rj_studio_ai/livia_pg/dialogue.py#L1701).

### 14. Orçamento de uma mensagem anterior

O segundo Luna consegue diferenciar “menos de” de “até” quando a cliente já informou o teto.

O valor precisa ser único e ainda vigente. [dialogue.py, linha 1261](https://github.com/zazacknazzo/rj-studio-ai/blob/b6986d3c7b2b8db64f9a39e53ebd1d94e0e65396/src/rj_studio_ai/livia_pg/dialogue.py#L1261) e [dialogue.py, linha 2588](https://github.com/zazacknazzo/rj-studio-ai/blob/b6986d3c7b2b8db64f9a39e53ebd1d94e0e65396/src/rj_studio_ai/livia_pg/dialogue.py#L2588).

### 15. Preço sem comparação

Informar um preço correto pode passar mesmo quando o revisor anotou o orçamento que a cliente acabou de mencionar.

O total cotado deve coincidir com o cálculo. A comparação exige evidência própria. [dialogue.py, linha 2676](https://github.com/zazacknazzo/rj-studio-ai/blob/b6986d3c7b2b8db64f9a39e53ebd1d94e0e65396/src/rj_studio_ai/livia_pg/dialogue.py#L2676).

### 16. Pergunta de confirmação

Uma fonte já citada ao conferir a situação da visita deixou de precisar ser repetida no parecer geral.

O vínculo com a visita exata permanece obrigatório. Perguntar ainda não autoriza gravar. [dialogue.py, linha 1846](https://github.com/zazacknazzo/rj-studio-ai/blob/b6986d3c7b2b8db64f9a39e53ebd1d94e0e65396/src/rj_studio_ai/livia_pg/dialogue.py#L1846).

## Dois bloqueios observados depois, com os Lunas reais

A avaliação O foi feita na revisão 3da5422. Estes dois casos vieram do ensaio independente e ficam separados dos 16 exemplos simulados.

**O08 · A vaga das 10h se perdeu.** A Agenda comprovou que o horário já oferecido tinha ficado indisponível e encontrou três alternativas. O revisor vetou o primeiro plano e autorizou apenas uma resposta informativa. A aplicação preservou o resultado da consulta, mas retirou do revisor a possibilidade de marcar a hora indisponível. A segunda avaliação aprovou o texto e classificou as quatro horas como chegadas. O programa reteve tudo diante de três vagas reais. A correção precisa separar a evidência pública de indisponibilidade da autorização para agir. Preservar o veto à gravação e manter uma nova escolha obrigatória para a alternativa. [Conferência de indisponibilidade](https://github.com/zazacknazzo/rj-studio-ai/blob/3da5422274f2858a819af78eff24710e872e5fa4/src/rj_studio_ai/livia_pg/slot_proof.py#L942).

**O12 · Duas pedicures em dias diferentes.** A primeira visita estava confirmada para 29/01. A cliente também autorizou a de 07/01. O primeiro voto deu aprovação geral, mas indicou dúvida sobre como o texto se referia às visitas. Na revisão da resposta refeita, os dois dias estavam corretos. O programa rejeitou o lembrete da visita anterior porque incluía a data sem repetir a hora. Numa verificação local, retirando apenas “do dia 29/01” e preservando o mesmo parecer, o texto passou. A segunda visita não foi gravada. A correção deve conferir a data citada com a visita real sem obrigar a repetir detalhes omitidos. [Conferência do lembrete](https://github.com/zazacknazzo/rj-studio-ai/blob/3da5422274f2858a819af78eff24710e872e5fa4/src/rj_studio_ai/livia_pg/visit_summary.py#L330).
