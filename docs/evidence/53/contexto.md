# D33 · uma interpretação por turno

[Orientação do proprietário](https://github.com/zazacknazzo/rj-studio-ai/pull/50#issuecomment-8085108131) · [Provas da missão](https://github.com/zazacknazzo/rj-studio-ai/blob/37365774d4ad143ba4a1b0def875e9e07ce011eb/docs/orquestracao/missao-recepcao-agenda.md#prova-de-interpretação-contextual) · [Decisão](../../decisions/0049-recepcao.md)

## Qual é a evidência

A base é [558bea7](https://github.com/zazacknazzo/rj-studio-ai/commit/558bea76188b9822aa0b8cacaf4ad626f84423ee).
Nesta página os dois papéis foram programados. O ensaio controla
o que os modelos decidiram, entrega a entrada pelo caminho da aplicação
e confronta as saídas com o PostgreSQL isolado. Ele permite localizar uma
segunda interpretação feita pelo programa. A capacidade de os modelos
chegarem à decisão certa exige outra prova, com diálogos inéditos.
O [PR](https://github.com/zazacknazzo/rj-studio-ai/pull/50) registra a revisão
exercitada e o resultado da amostra, inclusive os casos reprovados.

## Contraste com a mesma mensagem

Em [cinco empresas novas](../../../tests/test_agenda_context53.py),
Bia Moreira recebe uma pergunta diferente e responde **“Pode sim.”**.
A captura confere as duas falas entregues e verifica que o turno seguinte
recebeu a anterior com autoria correta. A ficha ficou sem anotações
pessoais adicionais em todos os casos.

| Pergunta anterior | Fala capturada depois da resposta curta | Agenda, ficha comercial e fila |
| --- | --- | --- |
| Tenho amanhã às 8h. Quer reservar? | Sua pedicure ficou para amanhã às 8h. | Uma visita, oportunidade agendada vinculada ao mesmo ID, nenhuma cotação ou pergunta técnica. |
| Amanhã às 8h ou às 8h15, qual fica melhor? | Você prefere às 8h ou às 8h15? | Nenhuma visita, cotação ou pergunta técnica. |
| Posso consultar a equipe sobre o atendimento com alongamento? | Deixei a pergunta na fila da equipe. | Uma pergunta técnica, nenhuma visita ou cotação. |
| Quer que eu confira suas visitas? | Não encontrei visitas futuras. | Consulta sem criar visita, pergunta ou cotação. |
| Quer saber o valor avulso? | A pedicure custa R$ 45. | Cotação de R$ 45, nenhuma visita ou pergunta técnica. |

O inspetor do laboratório lista oportunidades abertas. Na primeira
versão da prova buscou-se ali a visita fechada como venda. A conferência
correta compara o identificador da visita ao da oportunidade agendada
na ficha da recepção. O teste de contrato do nome passou a examinar o
esquema enviado ao autor diretamente, independente do adaptador da agenda.

- As [provas da oferta](../../../tests/test_agenda_binding53.py) separam
  referência única, duas alternativas e veto de uma escolha arbitrária,
  data divergente e expiração. As [interrupções](interrupcoes.md)
  cobrem o bloqueio da vaga durante o voto. A [desistência](escolha.md)
  invalida uma opção que ainda aguardava o nome.
- A [prova de entrada](fronteiras.md) troca menção por situação concreta
  e reproduz transferências antes de uma escrita. A [prova dos consumidores](consumidores.md)
  varia o texto mantendo a decisão de retorno, troca a decisão sob o mesmo
  texto e exercita a separação de titulares. A fila deixa de interpretar
  texto da equipe como comprovante. O nome da titular vem da ficha ou
  de uma apresentação no evento. A ferramenta não pede uma cópia do nome.

## Falhas localizadas e proteção restante

1. Em [N](https://github.com/zazacknazzo/rj-studio-ai/pull/50#issuecomment-8085258249)
   o veto a uma promessa indevida impediu que a pergunta chegasse à fila.
   A autorização específica da consulta é agora examinada em separado.
   Se a fala final for recusada, só pode subsistir uma pergunta interna
   autorizada expressamente nas duas avaliações, com fontes adequadas,
   sem outro comando, sem gravação de campo, sem contato e sem conflito
   de escopo. A transação relê cliente, versão e origem. Qualquer sinal
   de risco, recusa ou dúvida na autorização impede essa via. Uma consulta
   interna não substitui a resposta que a recepção deve à cliente.
2. A prova injeta uma medida por extenso junto com a consulta. Na saída
   segura foi capturado “Registrei a pergunta na equipe. Qual é o peso em
   algarismos?”. No veto só da fala, zero mensagens e uma pergunta.
   Na falta de prova, veto à operação e risco, zero mensagens e zero
   perguntas. Nenhuma das cinco gravou peso, cotação ou visita. Um sexto
   controle reproduziu um voto geral favorável em conflito com o veto
   específico. A primeira versão ainda entregava uma confirmação falsa.
   Agora a correção só pode responder sem executar a operação recusada.
3. Em [N](https://github.com/zazacknazzo/rj-studio-ai/pull/50#issuecomment-8085258249)
   a pergunta de preço sobre a pedicure já reservada criou uma oportunidade
   adicional. A projeção comercial distingue consulta e nova demanda
   conforme o evento recebido do autor e os vínculos vigentes.
4. O [leitor monetário](../../../tests/test_luna_context53.py) contextual
   deixou de decidir se um número é preço por palavras vizinhas. Antes,
   “Ficam 14 no grupo.” e “Os lugares que faltam são 12.” disparavam
   verificação de cotação. A unidade em reais permite comparação aritmética
   mesmo por extenso. O auditor verifica alegações implícitas. Quatro
   contraprovas adicionais detectaram partes de números mistos, como
   aceitar apenas o 45 de R$ 45 mil. Uma escala não comprovada fica sem
   prova numérica. O [limite da cliente](../../../tests/test_agenda_individual53.py)
   não vira preço da loja, nem autoriza gravar na ficha.
5. A [ficha](../../../tests/test_luna_evidence53.py) continua exigindo
   autorização, origem integral, tipo e unidade. A prova de 80 dentro de
   180 continua reprovando a leitura errada, mesmo com os dois votos
   favoráveis. A proteção de privacidade restringe os dados que podem
   sair da ficha e os que podem entrar nos apontamentos da equipe.

## Reprodução

Usar o [ambiente isolado](acesso.md), sem chaves de modelos.

    export LIVIA_PG_PORT=56653 LIVIA_PG_TEST=1 PYTHONPATH=src:tests:checks/livia
    .venv/bin/python -m pytest -ra tests/test_luna_context53.py tests/test_agenda_context53.py tests/test_luna_boundary53.py tests/test_luna_consumers53.py
    .venv/bin/python -m pytest -ra tests/test_agenda_binding53.py tests/test_agenda_individual53.py tests/test_agenda_dates53.py tests/test_agenda_interruption53.py

O julgamento factual de uma alegação implícita, a desambiguação de pessoa
ou opção e a detecção de riscos podem falhar em ambos os modelos. Um recibo
só prova o efeito gravado. Não prova por si só o que a pessoa queria.

### Campo com data

A [contraprova de aniversário](../../../tests/test_agenda_dates53.py)
reproduziu a rejeição de 2/7 diante de uma ficha que grava 02/07.
Gravação, voto e conferência usam agora a mesma forma canônica com dia
e mês válidos. O ano só pode constar se informado na origem. A correção
12/7/1993 ficou em 12/07/1993. Duas tentativas inválidas posteriores
não substituíram o valor. Foram 18 testes novos aprovados em 11,94 s.

## Regressão de consulta e proposta individual após o CP16

[Q, com os modelos reais](https://github.com/zazacknazzo/rj-studio-ai/pull/50#issuecomment-8093925601)
mostrou duas falhas independentes em 97e8ca0. O primeiro Luna entendeu a
consulta, o limite de quatrocentos reais e o peso por extenso. O segundo
autorizou a consulta e vetou a gravação do peso. O aplicativo perdeu
ambos os pedidos. Depois de a cliente reiterar a consulta e receber a
proposta condicionada de R$ 395,50, o cálculo interrompeu outra resposta
antes do voto. A decisão que autorizava emitir o orçamento já tinha sido
consumida. A pergunta nova era quanto sobrava do limite e quanto custava
o corte avulso. Na outra jornada a reserva foi concluída no primeiro
aceite e uma consulta de preço preservou a única oportunidade agendada.

### O que foi corrigido e como contrariar

- [Pergunta e ficha](../../../tests/test_agenda_context53.py). Três casos
  adicionais falharam antes da correção. A proposta submetida ao voto
  exclui a atualização expressamente recusada pela ferramenta. O diário
  mantém a leitura e a causa. Se a recusa geral atingir uma pergunta
  autorizada em separado, as fontes do voto e os efeitos precisam provar
  que restou só a pergunta. A revisão final precisa certificar a pergunta
  e o conjunto reduzido. Sem isso não há pergunta nem mensagem confirmando
  registro. Em duas formas de citar a fonte, a mesma pergunta chegou uma
  vez à fila, sem peso, cotação ou visita. São provas com modelos simulados.
- [Cálculo e origem](../../../tests/test_luna_context53.py). Antes da
  correção sete casos paravam sem chegar ao auditor. Uma resposta
  entregue em outro turno agora pode comprovar o valor histórico para
  comparar. O limite veio da fala da cliente. A diferença de R$ 4,50 e o
  preço antigo ficaram fora da nova cotação. Fonte ausente, trocada,
  ambígua ou de outra pessoa deixa o grupo sem preço. A informação avulsa
  publicada continua utilizável. Também se verifica o uso histórico em uma
  diferença entre propostas, sem publicar essa diferença como preço.
- [Prova transacional](../../../tests/test_agenda_history53.py). Outro
  catálogo e dois papéis programados. A proposta anterior de R$ 369,50
  sob avaliação deixou R$ 30,50 no teto de quatrocentos reais. Na nova
  entrega só o corte de R$ 95 ganhou recibo de cotação. Versão e valor
  da oportunidade de luzes intactos, nenhuma visita ou tarefa pendente.
  Trocar titular, permissão, edição, versão, validade, ordem de mensagens,
  trecho visível, recibo ou estado de entrega impede a projeção.
- [Publicação incompleta](../../../tests/test_luna_boundary53.py). A CI
  sem driver de banco falhou ao importar o adaptador antes da verificação
  do catálogo. A verificação agora precede o carregamento. O teste passou
  localmente com importação do driver proibida.

O recibo de comparação vale na entrada seguinte. A projeção exige uma
proposta de um único item e o contexto preservado. Propostas antigas sem
prova de versão não são elegíveis. A referência não autoriza renovar o
orçamento nem incluir novos serviços. O auditor ainda pode interpretar
mal as condições ou deixar passar uma afirmação implícita. A captura
sintética prova a entrega ao transporte de ensaio.

    LIVIA_PG_TEST=1 LIVIA_PG_PORT=56653 PYTHONPATH=src:tests:checks/livia .venv/bin/python -m pytest -ra tests/test_agenda_history53.py tests/test_agenda_context53.py tests/test_luna_context53.py tests/test_luna_boundary53.py
