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
