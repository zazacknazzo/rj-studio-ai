# #52 · Continuidade da conversa

[Missão](https://github.com/zazacknazzo/rj-studio-ai/issues/52) · [PR 50](https://github.com/zazacknazzo/rj-studio-ai/pull/50)
· https://github.com/zazacknazzo/rj-studio-ai.git · codex/livia-v2-integracao-operacional
sobre codex/livia-v2-crm-memoria em 55ded52. Um executor exclusivo publica,
com revisão independente. Confirmar exclusividade na troca. Somente cópias
isoladas, dados fictícios e captura. Sem produção, merge, implantação, alteração
do Worker remoto ou reutilização de verba. Salon Soft oficial.

## CP1 · reprodução

Base 3bb814f8fed00824225fdb374b3e53d74d390e97 confirmada na origem,
divergência 0/0. Main e320e59, D28. Clone separado, Python 3.14, PostgreSQL 17.
[Resultados](../evidence/52/README.md) e [decisão](../decisions/0048-continuidade.md).
A reprodução falha com zero visitas, como esperado. Núcleo C, cotação
e interpretação passaram. Sem inferência paga. Pendente integração contextual,
caminhos alternativos, contraprovas, ensaio real autorizado e Mac. Próxima
conferência em banco descartável, com a porta do laboratório no ambiente

    git fetch origin && git rev-parse HEAD '@{u}' && git rev-list --left-right --count 'HEAD...@{u}'
    LIVIA_PG_TEST=1 PYTHONPATH=src:tests .venv/bin/python -m pytest -ra checks/livia/regression52.py
    PYTHONPATH=src:tests .venv/bin/python -m pytest -ra tests/test_luna_interpret51.py tests/test_quote51.py tests/test_luna_c.py

## CP2 · integração contextual

CP1 de17276c1bcf64139c96081eb7d8058172f6eff6 conferido em origin, árvore idêntica
e divergência 0/0. Nova via no núcleo C, captura privada, canal, sugestão, memória,
CRM e ferramentas de agenda. [Visita](../evidence/52/agenda.md) e
[ficha](../evidence/52/crm.md). As respostas de fronteira foram programadas.
No primeiro recorte integrado passaram 31 controles em 153,50 s. Revalidados
separadamente os dois fluxos do canal com Worker local, a sugestão e a reabertura
em agenda externa no painel. Os controles negativos adicionais de troca de
serviço, inversão de preços, autorização, fontes e continuidade passaram no
núcleo. A revisão sem driver PostgreSQL detectou uma importação antecipada
em turn, movida para a execução. Núcleo, preços e revisão passaram sem o driver.
Mantemos separados os ensaios da base e da candidata. Pendente CI ampla,
atalho, comparação paga autorizada e julgamento humano. Não habilitar o canal.

    export PYTHONPATH=src:tests LIVIA_PG_TEST=1 LIVIA_WORKER_TEST=1 LIVIA_SEMANTIC_TEST=1
    .venv/bin/python -m pytest -ra tests/test_agenda52.py tests/test_crm52.py tests/test_luna_*52.py tests/test_catalog52.py
    bash scripts/ci_agenda.sh .venv/bin/python

## CP3 · ensaio e correção do recibo

Ponta 4f95cb1651f4b4c5151c6fffbcc9335c4a53f9d1 confirmada, 0/0. CI do
CP1 passou. [Diagnóstico com os Lunas reais](../evidence/52/README.md)
reprovou CP2. As 34 chamadas reservaram R$ 3,551232 e o uso medido foi
R$ 0,186516. O proprietário autorizou até R$ 70 no total e separou R$ 10
para teste pessoal com confirmação, sem transferência. O controle privado
de campanha conta tetos inteiros até conciliar cada partição encerrada.
Não repetir filas ou reutilizar autorizações.

Contrato de recibo restrito à fala, foco limitado ao histórico elegível,
guarda de escopo e interpretação de pedido humano. Passaram 32 verificações
de núcleo, escopo e galeria e três de foco em PostgreSQL e Worker local.
Um conflito de entrega persistente impediu o turno como previsto. O teste
isola esse conflito em transação revertida para observar apenas a recuperação
de fontes. CRM e memória passaram 61 controles na rodada anterior. A interface
passou uma jornada com adaptador simulado antes de mover a confirmação para
a abertura. [Protocolo](../evidence/52/revisao.md) e [teste pessoal](../evidence/52/mac.md).
Próximo passo é verificar o SHA, congelar, ensaiar com controle de saldo,
conciliar o estado por turno e anexar o resultado ao PR sem mudar a revisão
avaliada. A e B permanecem independentes. Sem aceite, merge ou ativação.

    git rev-parse HEAD '@{u}'
    git rev-list --left-right --count 'HEAD...@{u}'
    .venv/bin/python checks/livia/trial52.py --help
    .venv/bin/python checks/livia/gallery52.py --help
