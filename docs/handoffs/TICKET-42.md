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
