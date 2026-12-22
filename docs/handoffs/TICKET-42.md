# Lívia · #42 · C

zazacknazzo/rj-studio-ai, codex/livia-c-auditoria-factual, um integrador Codex.
Base origin/main 62f934569421639294d5c713226af0ba40eb59e7 conferida, 0/0.
Sem merge, canal, campanha, instalação ativa ou Worker remoto. Conferir exclusividade
e executar git fetch origin && git status -sb && git rev-parse HEAD '@{u}' antes de retomar.

## CP1

Mac, Python 3.14, clone novo. Porta padrão ocupada, cluster PostgreSQL 17.7
isolado em 56442, LIVIA_PG_PORT configurável. Na base passaram 19 testes de
texto livre e 3 de produto PG. Núcleo com dois pedidos livres/tipados separados,
correção única, contrato e medição por etapa. Reproduzir com
`.venv/bin/pytest tests/test_luna_c.py`. Próximo passo, integrar fluxo, cadastro,
financeiro, avaliação e captura. Sem autorização paga herdada. Git CLI somente
leitura, publicar via conector com SHA esperada e conferir árvore após fetch.

## CP2

CP1 remoto 7dee602ca3112c5b81ecb56d5a1ceecfa4d62872, 23 testes do contrato.
Worker em cópia local e diário com quatro finalidades. 36 testes Node e
7 de contabilização integrada com PG e workerd, incluindo perda de recibo
e timeout, passaram nesta execução. 100 cenários de gabarito sintético,
7 testes de métricas. Erros injetados para validar contadores, sem inferência real.
Reproduzir no Mac com LIVIA_PG_PORT=56442 LIVIA_PG_TEST=1 LIVIA_WORKER_TEST=1
`.venv/bin/pytest tests/test_luna_finance.py tests/test_luna_measurement.py`.
Pendente integração do fluxo, UI e provas ponta a ponta.

## CP3

CP2 remoto 7329f025edd45d9d746e3f19490dd8b7fdb3bd7d. Serviços, perfil,
diálogos, versão, núcleo e captura integrados. No Mac 65 passaram com
LIVIA_PG_PORT=56442 LIVIA_PG_TEST=1 .venv/bin/pytest tests/test_pg_{turn,product,catalog}.py
tests/test_luna_{c,measurement}.py tests/test_published_prose.py. Com Worker local
14 casos de canal C e 8 regressões do piloto passaram. Chrome com API sintética
validou catálogo em 1440, 390 e 320. A suíte direta sem o runner sinalizou
o bloqueio esperado de 22 testes G0. Repetidos pelo runner com proteção de rede,
71 passaram incluindo G0. Próximo passo, conferir PR e fluxo Chrome com API PG.
Reproduzir com .venv/bin/python scripts/check_telnyx_offline.py --python
.venv/bin/python -- tests/test_g0_staging_smoke.py tests/test_luna_c.py
tests/test_luna_measurement.py tests/test_published_prose.py.

## CP4 · PR #43

CP3 remoto 5324e67a99843181a7f963fa720f7eafeb45d3ab. Acrescentei teste privado
do rascunho salvo com revisão fixa, proteção do papel de cliente nas instruções,
contagens distintas de tentativas pagas e simuladas e prova da sessão com
adaptador interceptado. Chrome com API real da cópia e PostgreSQL verificou
cadastro, teste de rascunho, segunda auditoria, avaliação manual e publicação.
A suíte direta no Mac teve 3022 aprovados, 133 ignorados, 22 erros G0 e uma
falha de decodificação que depende de prlimit Linux. Os 22 passaram no runner
isolado e o teste de áudio passou em Linux sem rede, mesmo código. Nova rodada
focada com PG passou 65 testes. Sem chamada paga ou cliente. Consultar CI da
ponta e [procedimento de integração e reversão](../decisions/0042-livia-c.md).
Próximo comando em ambiente descartável com workerd local instalado

    LIVIA_PG_TEST=1 LIVIA_WORKER_TEST=1 LIVIA_PG_PORT=56442 .venv/bin/pytest tests/test_pg_turn.py tests/test_luna_channel.py tests/test_luna_finance.py

## CP5 · Teste privado autorizado

CP4 remoto 920de464db9a5fdca0763201c51602e6ef7adb44 com CI aprovada. Nova
autorização de R$ 10 acumulados somente para o teste interativo desta cópia.
O servidor recebe o teto na inicialização. Sem essa opção o teto interativo
continua R$ 1. Sem modo interativo só há simulação. Quatro tentativas reservadas
nos dois turnos fictícios de verificação. O primeiro expirou durante a auditoria
e ficou retido com custo parcial. Não repetir. Aumentado somente o prazo privado
para 25 s. O segundo teve aprovação sem alegações materiais, preservação literal
e uma captura local em fila, com 3632 ms de processamento e R$ 0,003120 estimados.
Sem dados para inferir qualidade ou falsos positivos reais. Não zerar o contador
ao retomar. Sem verba para campanha, cliente ou operação comercial.

Reproduzir sem custo em banco de teste com o adaptador interceptado

    LIVIA_PG_TEST=1 LIVIA_PG_PORT=56442 .venv/bin/pytest tests/test_pg_turn.py tests/test_pg_product.py tests/test_luna_c.py

Consultar o [procedimento privado](../decisions/0042-livia-c.md) e a CI do PR.

## CP6 · Teste de concorrência do Worker local

CP5 remoto b147f68dbbdc36aac7d5631d2fd3d88920c582da. Os 33 casos do comando
acima passaram, três deles em repetição após indisponibilidades locais. A CI
offline passou. No teste do Miniflare o corpo da concessão ficou indisponível
ao aguardar a resposta concorrente. Ler cada corpo assim que ele chega,
mantendo os dois pedidos paralelos, a exigência de um 200 e um 409 e todas as
conferências do recibo. Sem mudança no Worker ou no fluxo de produto.
Reproduzir com npm test --prefix infra/waha-authority e consultar a CI do PR.

## Recepção comercial no Mac · 22/12/2026

Base local do piloto C conferida contra 4e4ae73, incluindo as correções operacionais
de diagnóstico, prazo, controle de versão e fontes feitas no Mac após esse commit.
O perfil publicado fica no painel. O arquivo de personalidade de referência não
substitui Knowledge ou o catálogo. Usar o publicador com revisão e conferir o
documento anterior inteiro, alterando apenas a personalidade.

Na automação e na cópia privada, Luna 1 escreve uma mensagem livre e pode propor
um pedido interno no mesmo retorno. O texto da mensagem chega sem edição ao
Luna 2. As preferências precisam de trechos das mensagens da cliente. Uma
preferência inválida não concede a operação. A conferência humana é diferente
de consultar a agenda. A equipe recebe a solicitação em Pendências na transação
que vincula a saída aprovada ao episódio, pelo mecanismo de agendamento existente.
O painel só mostra os detalhes ao operador durante esse episódio. A Lívia
continua respondendo até a equipe assumir ou surgir uma pausa independente. As sugestões manuais
continuam em texto e não abrem pedidos.

A auditoria continua factual. O esquema exige fonte para suporte e contradição,
o verificador local mantém as checagens de escopo, trecho e coerência. Falhas
técnicas retêm a resposta. Não há chamadas adicionais, mudança nos tetos ou
reenvio. A captura offline é uma simulação, sem prova de fluência. Para reproduzir
em PostgreSQL descartável e Worker local com Playwright já instalado, executar

    LIVIA_PG_TEST=1 LIVIA_WORKER_TEST=1 LIVIA_PG_PORT=56444 python -m pytest tests/test_luna_reception.py tests/test_luna_appointment_channel.py tests/test_luna_channel.py tests/test_pg_turn.py

Verificações locais incluíram o fluxo de pendência com intervenção e devolução,
rejeição de reserva, correção auditada, orçamento, duplicatas, privacidade e
versão concorrente. Usar a cópia de segurança anterior para reversão do código
com o canal pausado, sem perder mensagens posteriores nem reinicializar os livros
de gastos. Não transferir credenciais, conversas ou bancos para o repositório.

### Acréscimos ao pedido durante a coleta

O gerador diferencia a oferta de serviço da disponibilidade de horário. O auditor
recebe a capacidade de reunir vários serviços enquanto o pedido está em preparo.
Ela não prova o envio do pedido, uma vaga, a execução conjunta ou o preço de um
pacote. A reauditoria continua obrigatória em caso de correção. Validados 40 testes
de contrato e integração e um turno fictício com os dois modelos na cópia privada.
Reproduzir sem custo com o ambiente de teste anterior e os testes de recepção.

### Continuidade após pedir confirmação de horário

Uma preferência enviada para conferência aparece em Pendências, sem transferir o
controle da conversa. Perguntas de acompanhamento mantêm o pedido aberto.
Uma atualização aprovada substitui as preferências no mesmo pedido. A equipe
assume, resolve e devolve a conversa em etapas distintas. Resolver não confirma
uma vaga. As pausas humanas e os demais motivos de revisão continuam prioritários.

Para um pedido legado entregue, a migração exige o canal restrito em pausa,
um único participante e a revisão do episódio e de todas as entradas posteriores.
O arquivo temporário reviewed-appointment.checkpoint junto ao diário deve conter
o digest exato do banco revisado. Sem correspondência, o bloqueio é mantido.
Remover esse arquivo após verificar a transição. Não reprocessar mensagens.

### Conferência de totais e atualização de pedidos

O gerador propõe a composição dos valores junto da fala e das preferências.
O cálculo local confere as somas propostas contra preços publicados em centavos,
com quantidade, variante, valor inicial e diferença em relação a um valor citado.
Ele não escolhe serviços, não decide se a cliente quer comprar e não edita o texto.
A auditoria verifica o sentido dos valores, das condições, da composição e de cada
operação. Uma soma certa sozinha não autoriza o envio. A auditoria referencia
frases por número e o servidor extrai o trecho literal. A decisão, as referências,
o escopo, o prazo e o orçamento continuam obrigatórios.

O campo de horário pode incluir alternativas literais e mantém a ordem declarada.
A retirada de uma acompanhante pode gerar, na mesma resposta, o recálculo e a
atualização da pendência. A conferência de horários permanece humana. Verificar
sua persistência na caixa de entrada após cada alteração. Em ambiente isolado,
executar os testes de test_quote_proof, test_luna_proofs e test_luna_appointment_channel.

## Recuperação de uma saída incompleta

Quando o provedor confirma o esgotamento de tokens e o uso é verificável, a
primeira tentativa pode aproveitar as etapas de correção já previstas. O limite
continua em quatro chamadas por entrada, cada uma com sua autorização e seu
recibo. Se a primeira geração terminou incompleta, a conferência inicial apenas
identifica fontes pertinentes ao pedido. Essa etapa só aceita identificadores
da base e da conversa atual. Se faltou o primeiro parecer, a proposta sem
parecer é descartada. Em ambos os caminhos o Luna 1 redige de novo, o Luna 2
confere integralmente a nova proposta e só o texto aprovado pode sair.

As regras de prazo, saldo, escopo, revisão da publicação, atendimento humano e
mensagens posteriores continuam valendo. Filtro de conteúdo, dados inválidos,
tempo esgotado ou uso incerto não acionam essa recuperação. Uma segunda
interrupção encerra o turno. A mudança vale para novas entradas. O diagnóstico
registra a etapa incompleta sem armazenar texto parcial. Para reproduzir, execute
os testes de test_luna_c e test_luna_channel com o canal local descrito acima.
