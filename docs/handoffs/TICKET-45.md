# Lívia · #45 · Agenda V2

zazacknazzo/rj-studio-ai · branch exclusiva codex/livia-v2-agenda.
Um integrador Codex no Mac autorizado pelo proprietário, agentes com arquivos separados.
Confirmar exclusividade humana na troca. Sem merge, deploy, Acer, Worker, gasto,
clientes reais, mensagens externas ou alteração comercial. Ler AGENTS e docs/specs/V2.md.
Antes de retomar, parar se houver divergência ou outro escritor.

    git fetch origin && git status -sb && git remote -v && git rev-parse HEAD '@{u}'
    git rev-list --left-right --count 'HEAD...@{u}'

## CP0
Base e último origin/main conferido 5131d1eff4ab7fccdaac1daeaa11e64e47ca8442,
clone novo, branch remota ausente, 0/0 na base. Índice vazio do clone parcial
reconstruído com git read-tree HEAD, árvore limpa. Especificação aprovada.
Pendente motor, interface, captura e provas. Reproduzir em cluster dedicado
com requirements/ci.lock e pilot.txt e registrar a execução própria.

    LIVIA_PG_PORT=56445 LIVIA_PG_TEST=1 .venv/bin/pytest tests/test_pg_product.py
