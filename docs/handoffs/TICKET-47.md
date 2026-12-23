# Lívia V2 · [#47](https://github.com/zazacknazzo/rj-studio-ai/issues/47)

Origem https://github.com/zazacknazzo/rj-studio-ai.git. PR #46 aberto, base
codex/livia-v2-agenda d7e12e37edc8819ca77a3f1e018007dbdb96657c.
Branch exclusiva codex/livia-v2-crm-memoria. Worktree próprio, um integrador
Git por vez. Confirmar passagem de exclusividade com o proprietário. Não
substituir trabalho divergente. Ler AGENTS.md e docs/specs/V2.md §7.
Somente sintéticos e captura local. Zero gasto autorizado, sem acesso comercial,
Salon Soft, Acer, canais, Worker remoto, credenciais, deploy ou merge.
AUD-01 e AR-02 mantidos. Não copiar pastas de dados nem segredos para o Git.

    git fetch origin && git status -sb && git remote -v && git rev-parse HEAD '@{u}'
    git rev-list --left-right --count 'HEAD...@{u}'

## CP0 · Diagnóstico e referência

Branch ausente na origem, criada na base acima e confirmada em 0/0. Este Mac
tem leitura Git anônima. Para publicar, o integrador usa o conector GitHub,
blobs pelo SHA do índice, árvore conferida, commit de um pai e atualização
fast-forward com SHA esperada. Conferir a ponta no origin após cada publicação.
Mac arm64 Python 3.14.7. PG 17.12 nativo exclusivo no loopback 56448, pgvector
0.8.2 compilado e distância cosseno de vetores ortogonais = 1. Na base passaram
3 testes de test_pg_product em 59,27 s. Chrome em 1440, 1366, 820, 390 e 320
na cópia sintética de CP9. Referência de Pendências em docs/evidence/crm47.
A Agenda tem grade e relógio aprovados. A fila abre vazia, a simulação ocupa o
topo de Conversas e o rascunho se perde ao trocar de aba. O teste novo do agente
em test_luna_assistance.py reproduziu 409 em suggestions-on após veto factual
e quatro chamadas simuladas. Correção, cadastro, memória, tarefas, telas e
provas integradas em andamento. Sem inferência paga. Próxima reprodução local

    LIVIA_PG_TEST=1 LIVIA_PG_PORT=56448 LIVIA_WORKER_TEST=1 .venv/bin/python -m pytest tests/test_luna_assistance.py

## CP1 · Sugestões no canal supervisionado

CP0 confirmado em 1c4854c0f238f0010ebee9c44f46218a5d17a0be. [PR #48](https://github.com/zazacknazzo/rj-studio-ai/pull/48)
dependente de #46. Corrigida elegibilidade e separada a autorização de resposta.
O mesmo veto após quatro chamadas exige revisão humana. A mensagem seguinte
permite nova sugestão auditada. PG 17.12 e workerd locais. Agente executou
5/5 na seleção de sugestões e um caso geral com opt-out e publicação. O teste
vermelho do CP0 agora passa. Ruff do lote passou. Captura de transporte,
inferências simuladas, custo externo zero. Em integração no worktree, testes
de cadastro 3/3, dois da Agenda, um de assistência e dois de fila passaram.
Pendentes a publicação desse conjunto, memória, revisão visual e CI integral.

    LIVIA_PG_TEST=1 LIVIA_WORKER_TEST=1 LIVIA_PG_PORT=56448 .venv/bin/python -m pytest tests/test_luna_assistance.py tests/test_luna_channel.py
