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
