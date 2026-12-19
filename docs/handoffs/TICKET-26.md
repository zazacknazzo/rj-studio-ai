# Retomada da Missão 1 · #26

Origin https://github.com/zazacknazzo/rj-studio-ai.git
Base 63a3f205804caeacceed8332633e22693ddbc3eb, branch exclusiva
codex/livia-s35-postgres-aud01. Escritor humano confirmado nesta sessão,
um integrador publica. Na troca confirmar exclusividade novamente. Ler AGENTS,
#25, #26 e [spec](../specs/LIVIA-M1.md). Não transferir .local, dados ou segredos.
Só Mac e sintéticos. AUD-01 aberto (rollback conjunto), AR-02 restrito. Sem
Acer, S2.5, operação comercial, contratação, deploy, merge ou Missão 2.

Antes de escrever, executar no clone e parar se divergente ou com WIP concorrente.

    git fetch origin && git status -sb && git remote -v && git worktree list
    git rev-parse HEAD '@{u}' && git rev-list --left-right --count 'HEAD...@{u}'

Reproduzir em venv conforme docs/operations/livia-s3.md e registrar resultado próprio.

    p=.venv/bin/python
    "$p" scripts/check_telnyx_offline.py --python "$p" -- tests/test_livia_companies.py

## CP0 · 18/12/2026
Base remota acima verificada, igualdade 0/0, clone limpo e isolado. Branch
ausente, criada na base com conector GitHub. Git local sem login de publicação,
usar commits fast-forward com SHA esperada e comparar árvore e SHA após fetch.
Mac arm64 Python 3.14.7 ci.lock, pip check, testes S2 e S3 23 passaram em
47,48 s. Guia PR 21 em 5b9abc2, ADR 0035. CP1 em desenvolvimento, contratos
de UI e identidade em paralelo. Próximo comando para verificar serviço local
após criar segredo privado e subir Compose dedicado
`docker-compose -f compose.pilot.yaml ps`. Obter SHA atual de origin.
