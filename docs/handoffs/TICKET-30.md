# Lívia · inteligência comercial · #30

Origin https://github.com/zazacknazzo/rj-studio-ai, branch exclusiva
codex/livia-inteligencia-comercial. Um integrador, exclusividade concedida
pelo titular para esta sessão. Outra conta precisa reconfirmar posse.
Sem merge, produção, Acer, Cloudflare ativo, chamadas pagas, dados privados,
alteração de orçamento, #29 ou VPS. Não operar a instalação da #28.

A cada retomada observar AGENTS, #30, ADR 0039 e executar antes de escrever

    git fetch origin && git status -sb && git remote -v && git worktree list
    git rev-parse HEAD '@{u}' && git rev-list --left-right --count 'HEAD...@{u}'

Exigir igualdade e ausência de WIP concorrente. Registrar o próprio teste.
O SHA de cada publicação consta no checkpoint seguinte, ponta em origin.
Publicação pelo conector com pai esperado, sem force, árvore conferida por Git.

## CP0

Base #28 e branch nova verificadas em a0bee62cc2914fe7447cef73a3601c335b361f23.
Worktree dedicada limpa, Python 3.14.7, PostgreSQL 17.7 sintético em loopback
59330 via cluster.LOCAL sobrescrito apenas no processo de testes. 60 testes
de native_quote, native_factual_guard e published_native, 7 do gateway,
31 da autoridade local após npm ci (Miniflare ausente na primeira tentativa).
Replay congelado em docs/evals/livia30/base.json. Propostas escritas à mão,
perfil sintético v5, 20 medições locais por caso, relógio teórico desde a
última entrada (rajada a cada 0,4 s), sem rede, fila ou inferência. Tokens
o200k_base do JSON e projeção conservadora do perfil interno, sem cache ou
raciocínio. Não são fatura ou avaliação comportamental. Risco e opções no ADR.
Próximo passo para reproduzir em CP0 após instalar dev, requirements/pilot.txt,
tiktoken e disponibilizar o vocabulário público em cache

    .venv/bin/python tests/replay_livia30.py

## CP1

CP0 conferido em 300febecf56f2f7c6af12f9a0306115ce73edd84. Proposta comercial
tipada no adaptador existente, ativação no store por empresa somente com
perfil nativo. Sem alteração de configuração ativa. Resposta integral e
segmentos mutuamente exclusivos. Referências só restringem evidência.
Silêncio conserva métrica e consome a posse do turno sem gerar entrega.
189 testes de contexto, voz, steering, orçamento e adaptador, mais 44 focados
com sobreposição. Ruff do recorte passou. Veto lexical pode falhar nos dois
sentidos. Preparação de captura e memória em arquivos separados, ainda fora
deste commit. Próxima verificação antes de ligar as fronteiras de CP2

    .venv/bin/pytest tests/test_commercial.py tests/test_commercial_turn.py

## CP2

CP1 conferido em f0b843000eefc978b387f7dd81951c093d80f83e. Modo comercial
preserva líder, limite de oito entradas e 4096 bytes. Janela 1 s para pergunta,
4,5 s para trecho aberto, 1,6 s neutra, até 7 s no total. Controles continuam
no ingresso. Avaliar latência de rajadas reais antes de promover. Não separam
frases por pontuação. Primeiro balão imediato após validação, pausa residual
de até 950 ms ou 500 ms urgente, sem sleep. Somente captura sintética com
extensão instalada recebe segmentos. Resposta integral segura nas demais.
Após corrigir chamada com argumento posicional fora de ordem, 106 testes
passaram em 11,11 s. Prefixos avaliados por heurísticas, sem garantia semântica.
Próximo passo após conferir origin, reproduzir e ligar captura em PG isolado

    .venv/bin/pytest tests/test_rhythm.py tests/test_ycloud_batching.py

## CP3

CP2 conferido em 096f42eda1318bef03d5343a7e42b5f867dac8a4. migrate_lab
adiciona tabelas apenas ao simulador PG, sem tocar em schema001 nem canal
selado. Usar banco descartável por empresa. Aplicar como owner via provision_db.
Pilot() desligado. Pilot(True, 1) ou até 3 para replay explícito. Uma reserva
simulada de inferência por troca, outra contagem para submissões possíveis
(inclui canceladas). A primeira entrega normal ancora o diário, e cada sufixo
exige novo marcador, permissão efêmera e recibo local. Consulta de histórico
só projeta aceites. Perda de prova bloqueia, sem retry. Para reverter, pausar
e reconciliar, manter tabelas para conservar histórico, limitar a um balão.
Nenhuma ativação real, extensão externa ou autorização financeira.

28 testes PG iniciais. Após revisão independente, proteção de recibo contra
aceite inventado, expiração de lease no boot, revisão editorial de balão único
e ordenação de lote antes de truncar histórico. 26 testes de integração PG e
35 de histórico, reação e agrupamento passaram. Ruff passou. Próximo comando
no ambiente isolado com cluster.LOCAL fixado em 127.0.0.1 porta 59330, via
wrapper local fora da branch (receita a documentar no CP5)

    ../pgtests tests/test_pg_segments.py tests/test_pg_commercial.py

Pendente CP4, especialmente esquecer com captura parcial, e CP5 incluindo
regressões de total condicionado, promessa de prazo e falso horário.

## CP4

CP3 conferido em 87001c34d9c63535f24692cb3a6521415c84035b. Memória
progressiva relacional no banco dedicado de laboratório. Origem e revisão
por conversa, resumo datado com teto de 640 bytes, projeções de preferências,
conflitos, etapa e pendências. Métricas apenas de comprovantes sintéticos
protegidos. Ver [operação e reversão](../operations/livia-memory.md).
A revisão apontou risco de esquecer durante entrega. Exigir pausa, impedir
envio em trânsito e recusar planos anteriores à barreira de esquecimento,
inclusive após reinício e com o perfil desativado. Auditoria preservada.
31 testes de integração de memória e contexto, mais 35 do recorte PG de
memória, captura e balões, com sobreposição. A extração é limitada e não há
integração financeira. Pendente avaliação e revisão de CP5. Próximo comando
no mesmo cluster sintético após verificar a ponta

    ../pgtests tests/test_relationship_memory.py tests/test_pg_commercial.py

## CP5 · parecer para auditoria

CP4 conferido em 074dc2e6ee663de6588634b272c4277bb2aa0e8f. A ponta da
Missão 2A continuava em a0bee62 na última leitura. Ver [avaliação e plano
de integração](../evals/livia30/README.md), [14 pares](../evals/livia30/conversas.md)
e [roteiro](../evals/livia30/roteiro.md). Nenhuma alteração na instalação.

Segunda revisão independente confirmou os reparos do CP3 e indicou a janela
entre leitura do contexto e início da inferência. Agora a memória confere a
barreira ao adquirir o direito de gerar e exige esvaziar chamadas iniciadas
antes de esquecer. Regressões de promessa de horário, prazo, fonte e condição
de total. Calibração da janela neutra para 1,15 s. O primeiro teste do limite
de 7 s ainda usava a janela anterior, corrigida a hora de chegada sintética
para isolar esse limite. Ruff encontrou uma linha longa na guarda em preparação
durante CP4, corrigida. Revisão cega por IA com propostas manuais, sem aprovação
humana ou prova de ganho real. A ficha incompleta bloqueou o aceite.

No Mac, 3027 testes passaram, 109 ignorados e uma falha na rodada geral offline
durante CP5. O decodificador real exige prlimit ausente aqui. Reproduzido na
base CP0. Não simular esse limite, repetir em Linux. Em separado, PostgreSQL
isolado passou 110 em 136,55 s sem o cutover legado, que invoca contêiner
da instalação pelo nome. 12 de memória passaram após acrescentar retomada
em quatro e oito dias. Recorte de regressão após calibração passou 231
e a seleção final com bloqueio de sockets IP passou 92 em 1,81 s.
Contagens se sobrepõem. 31 testes locais da autoridade, Ruff e pip check
passaram. Não foi feita validação externa, ativação, cobrança ou alteração
de autorização. Preservar a extensão e o cursor de esquecimento na reversão.

Próximo passo após obter posse exclusiva, seguir o roteiro em worktree
descartável, conferir origin e registrar a reprodução própria

    .venv/bin/python scripts/check_telnyx_offline.py --python .venv/bin/python -- tests/test_commercial.py tests/test_commercial_turn.py tests/test_rhythm.py tests/test_livia30_replay.py tests/test_livia_blind.py

Aguardar auditoria do orquestrador. Pendentes avaliação humana, inferência
real autorizada, validação de entrega e custos, revisão de contrato da
testemunha para múltiplos balões. Sem replanejamento semântico.

## Fechamento da verificação

CP5 remoto confirmado em 1ce10d9a355614dff04017b5e37d6307f4db7625.
Após a publicação, extração limpa com git archive desta SHA, repetição
da seleção acima em 2,10 s, 92 aprovados, Ruff integral aprovado. Diff
desde a0bee62 sem erros de espaço. JSON e links internos do relatório
conferidos. O PostgreSQL 17.7 de laboratório foi parado e a branch 2A
continuava em a0bee62. Este registro apenas documenta a verificação.
Consultar origin para a ponta incluindo este registro. Próxima ação de
auditoria em outra conta após comparar origin e reproduzir o recorte

    git diff --stat a0bee62cc2914fe7447cef73a3601c335b361f23..HEAD

Nenhuma integração autorizada. A aprovação segue pendente.
