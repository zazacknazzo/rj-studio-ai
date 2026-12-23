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

## CP2 · Cadastro, oportunidades, memória e fila PostgreSQL

CP1 remoto conferido 1235080c08f248a4c98f978b59bb3569216bcbc3. Integração opt-in no mesmo PgStore
e na mesma Agenda, sem mexer no canal comercial. Campo, contato, oportunidade,
vínculo e tarefa têm controles de revisão próprios. Cada empresa possui seu banco
com autenticação do piloto. Gerência tem acesso completo, demais perfis mantêm
as colunas concedidas na Agenda. Na cópia de trabalho, reabertura sobre os dados
da Agenda e massa com 45 fichas, 7 conversas e 10 clientes na fila de hoje.
2/2 testes de fila passaram, inclusive disputa real entre sessões, isolamentos,
histórico, visita que cancela lembrete e resolução com pausa. Primeira série
de memória do agente passou em 29 casos de extração e 3 com PG. Recuperação
preliminar de 7/8 com MiniLM local e RRF, 3/8 só textual. Modelos de conversa
simulados. Sem despesa. Regressão de nome após expiração de uma oferta
reproduzida e corrigida, repetição focada passou. Em curso CI integrada,
revisões, versão final das telas, instalação e provas. As mudanças locais
ainda sem publicação precisam ser conciliadas antes de trocar de conta.
Usar Postgres descartável com pgvector 0.8.2 e requisitos do job agenda-postgres.

    .venv/bin/python scripts/livia_memory_model.py
    LIVIA_PG_PORT=56448 LIVIA_SEMANTIC_TEST=1 bash scripts/ci_agenda.sh .venv/bin/python

## CP3 · Recepção integrada

CP2 remoto conferido 938c9127b60532eb2a3f9f2c5e7b44091bb602e6. [Job PG](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/51417199768/job/158876197917)
passou 188/188 sem skips em 301,11 s. Workerd verde. O job offline parou na
triagem de segredos. Verificado independentemente o SHA-256 público de
tokenizer.json no arquivo e no manifesto LFS da revisão fixada. Registrada só
a fingerprint desse achado histórico. Nova varredura local de 200 commits sem
achados. Ruff, format, pip check e sintaxe JavaScript passaram neste lote.
CRM, histórico, oportunidades, campos, retornos, fila e sugestão integrados na
casca da Agenda. Inspeção Chrome e WebKit em cinco larguras, toque emulado.
Corrigidos resumo vertical a 320 e 390, contraste e peso do texto, primeira
seleção, reordenação, foco e perda da primeira letra no WebKit. A confirmar
após os ajustes finais. Agente validou 5/5 adicionais de cadastro e fila,
testou revalidação de recibo ao mudar titular. Em curso provas de UX, CI
da nova ponta, pacote do Mac e galeria. Custo externo zero, captura local.
Próxima reprodução após verificar igualdade com a origem

    LIVIA_PG_PORT=56448 LIVIA_PG_TEST=1 LIVIA_SEMANTIC_TEST=1 .venv/bin/python -m pytest tests/test_crm.py tests/test_care_tasks.py tests/test_memory_pg.py

## CP4 · Recibos e eventos atrasados

CP3 remoto 27b87192b6a6133694bce507cebd80b9939247b6. [CI verde](https://github.com/zazacknazzo/rj-studio-ai/actions/runs/51418676581).
PG e workerd integrados 193/193 em 272,12 s. Offline 3.109 passaram e
27 foram pulados em 445,04 s, incluindo testes condicionados ao PG.
Fixtures verdes. Uma execução integral local foi interrompida pelo reinício do
aplicativo Codex e não conta como aprovação. Conferidos origin 0/0 e retomada
no PG isolado. Reproduzida a substituição de Queratina por Microlink quando
a entrega de uma fala antiga chegava depois. Corrigido o uso da data de
origem também na montagem do contexto. Repetição de memória e concorrência
35/35 em 79,19 s. [Amostra e limitações](../evals/V2/README.md). Para
confirmação perdida, a escrita privada agora pode ser consultada com o
recibo da operação exata. Testes de assistência e fila 3/3 no Mac.
[Provas de canal](../evidence/crm47/CANAL.md). Sem envio ou custo externo.

Em progresso no worktree, revisão do vínculo e da troca de titular,
reativação após erro de classificação, formulários acessíveis, abertura
privada pelo Finder, galeria e provas no Mac. Reproduzir na cópia de testes

    LIVIA_PG_PORT=56448 LIVIA_PG_TEST=1 LIVIA_SEMANTIC_TEST=1 .venv/bin/python -m pytest -ra tests/test_memory*.py tests/test_agenda_assist.py tests/test_care_tasks.py
