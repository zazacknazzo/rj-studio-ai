# Continuidade da experiência da Lívia · #33

Origem https://github.com/zazacknazzo/rj-studio-ai.git · main conferida em 40025304d478bce94c3d2620663c48c39428d876. Branch exclusiva codex/livia-ux-produto criada nessa base. Coordenação de um integrador no Mac nesta ordem CP0–CP3. Confirmar exclusividade humana a cada troca de conta. Consultar a [ordem](https://github.com/zazacknazzo/rj-studio-ai/issues/33) e o [complemento](https://github.com/zazacknazzo/rj-studio-ai/issues/33#issuecomment-7890956086). Sem merge, instalação operacional, cliente, provedor, uso pago ou deploy. #30 isolada, #29 e #32 adiadas. AUD-01 aberto e AR-02 restrito.

## CP0

Base e ponta da branch verificadas iguais antes de editar. Cinco commits sobre a #28, incluindo a0b52eb e 5a397a5 da #31. [Análise em navegador](../evidence/ux33/CP0.md). PostgreSQL 17.7 exclusivo em 127.0.0.1 porta 59433. Python 3.14.7 e Playwright 1.66.1. Teste de resposta humana aprovado em 4,66 s. Em andamento CP1, depois CP2 e regressão CP3. Uma tentativa inicial clicou em Detalhes já aberto em desktop. Corrigido o roteiro e repetida a captura. Sem transferência de .local, dados, senhas ou sessões.

Após conferir a ponta, reproduzir em clone sem credenciais com cluster descartável preparado conforme a documentação da #31, ajustando a porta para o banco exclusivo.

    git fetch origin && git status -sb && git rev-parse HEAD '@{u}' && git rev-list --left-right --count 'HEAD...@{u}'
    LIVIA_PG_TEST=1 PYTHONPATH=src:tests .venv/bin/python -c 'from rj_studio_ai.livia_pg import cluster; cluster.LOCAL.update(host="127.0.0.1",port=59433); import pytest; raise SystemExit(pytest.main())' -o addopts= -q tests/test_pg_gateway.py::test_manual_reply

Parar em divergência ou alterações de outra conta. Conferir árvore e SHA após cada publicação normal. Obter SHA atual em origin e na issue.

## CP1

CP0 remoto conferido em ef78b977d706d1f759b2409203685a181e2b89be. Variáveis compartilhadas, foco, movimento reduzido, acesso por contexto, perfil, saída e revisão administrativa. O modo público do acesso é informativo. A autorização continua no servidor. Resumo mensal estruturado dos mesmos valores já disponíveis no painel autenticado. Adaptador da #31 separado da operação. Chromium em 1366 e 320 com entrada, recuperação, conta, administração e cadastros, sem rolagem horizontal. Corrigido o empilhamento dos dados no perfil estreito. Sintaxe JS e Ruff verificados. CP2 em andamento, incluindo integração do CSS na caixa, formulários, textos, filas e revisão conjunta. Na retomada conferir divergência e repetir o teste de resposta humana acima. Reexecutar a suíte PG após estabilizar o adaptador.
