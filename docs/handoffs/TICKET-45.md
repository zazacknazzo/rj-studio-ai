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

## CP1 · Persistência e captura
CP0 remoto dc26c5cc63fe646ca77fc203e54c962282789c54 conferido.
Python 3.14.7, PostgreSQL 17.7 em Docker local 56445. Base test_pg_product 3/3.
Motor e captura opt-in, publicação, perfil e habilitações. Nos testes dos agentes,
test_agenda_pg 4/4 e test_agenda_chat 5/5 incluindo disputa, pausa e recuperação.
Runner conjunto inicial 3/3 durante desenvolvimento. Modelos simulados.
Script de demonstração sem canais. UI e provas visuais em andamento. Não copiar .local.
Próxima execução no cluster dedicado após verificar a ponta e a exclusividade

    LIVIA_PG_PORT=56445 LIVIA_PG_TEST=1 .venv/bin/pytest tests/test_agenda*.py
