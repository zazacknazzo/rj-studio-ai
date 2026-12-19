# Roteiro de reprodução local da #30

Usar checkout novo descartável, sem instalações privadas, .env ou serviços do
piloto. Executar na raiz do repositório. Conferir origem, posse e SHA conforme
[TICKET-30](../../handoffs/TICKET-30.md). Pré-requisitos do ensaio são Python
3.14, PostgreSQL 17 com binários locais, Node e dependências de teste.
A instalação de pacotes e a primeira carga do vocabulário usam fontes públicas.
Não carregar chaves nem iniciar o canal. No ensaio em Mac, os binários PG 17.7
vieram de @embedded-postgres/darwin-arm64 17.7.0-beta.16 em diretório de trabalho,
sem instalação global. Para Linux usar prlimit e ffmpeg nos testes de áudio.

```bash
python3 -m venv .venv
p=.venv/bin/python
"$p" -m pip install -e '.[dev]' -r requirements/pilot.txt tiktoken==0.14.0
mkdir -p work
export TIKTOKEN_CACHE_DIR="$PWD/work/encoding"
"$p" -c 'import tiktoken; tiktoken.get_encoding("o200k_base")'
.venv/bin/ruff check .
"$p" scripts/check_telnyx_offline.py --python "$p" -- tests/test_commercial.py tests/test_commercial_turn.py tests/test_rhythm.py tests/test_livia30_replay.py tests/test_livia_blind.py
(cd infra/waha-authority && npm ci --no-audit --no-fund && npm test)
```

Para a suíte geral, executar o mesmo check sem seleção. O isolamento de rede
do script bloqueia sockets Python IP e limpa o ambiente. Os casos de PostgreSQL
são executados em separado. O teste legado de cutover chama um contêiner
operacional pelo nome e fica fora deste roteiro.

## Banco exclusivo

Executar o bloco abaixo em Bash numa worktree nova. Fixar PG_BIN na pasta de
binários do PostgreSQL. Exige porta local 59330 livre. Se ocupada, não parar
outro serviço. O bloco recusa reutilizar .local e gera uma senha descartável
fora do Git. O trap para somente o cluster criado pelo bloco. Não copiar a
senha, backups ou bancos para outra instalação.

```bash
(
set -eu
umask 077
: "${PG_BIN:?Defina a pasta de binários PG 17}"
mkdir -m 700 .local
openssl rand -hex 32 >.local/pg-owner
pgroot=$(mktemp -d "$PWD/work/pg30.XXXXXX")
"$PG_BIN/initdb" -D "$pgroot" -U postgres --pwfile=.local/pg-owner -A scram-sha-256 -E UTF8 --locale=C
"$PG_BIN/pg_ctl" -D "$pgroot" -l "$pgroot/server.log" -o "-h 127.0.0.1 -p 59330 -k ''" start
trap '"$PG_BIN/pg_ctl" -D "$pgroot" -m fast stop' EXIT
export LIVIA_PG_TEST=1
.venv/bin/python -c 'import pytest,sys
from rj_studio_ai.livia_pg.cluster import LOCAL
LOCAL.update(host="127.0.0.1",port=59330)
sys.exit(pytest.main(sys.argv[1:]))' tests/test_pg_{commercial,gateway,identity,product,segments,store,ycloud}.py tests/test_relationship_memory.py

base=$(mktemp -d "$PWD/work/base30.XXXXXX")
git archive 300febecf56f2f7c6af12f9a0306115ce73edd84 src tests pyproject.toml | tar -xf - -C "$base"
for root in "$base" "$PWD"; do
  export PYTHONPATH="$root/src:$root/tests"
  .venv/bin/python "$root/tests/replay_livia30.py"
  .venv/bin/python scripts/livia_reservation.py
  .venv/bin/python scripts/livia_capture_eval.py
done
)
```

O replay importa código e casos da mesma revisão. A medição de captura usa o
script atual para as duas revisões e exige um banco novo por rodada. A aplicação
do laboratório usa migrate_lab e lab_pump, perfil publicado e Pilot(True, 3)
no teste positivo. Os turnos prévios são semeados antes do relógio. Cada troca
substitui só o HTTP do modelo e o envio externo. Os campos usage dos dublês
são fictícios e ficam fora da análise de custo. Aberturas .local e work são
descartáveis nesta cópia depois de parar o banco.

## Nova avaliação humana

Gerar um caderno novo em pasta inédita. A chave de revisão publicada refere-se
somente à leitura editorial por IA. Não reutilizá-la com avaliadores humanos.

```bash
.venv/bin/python scripts/livia_blind.py prepare docs/evals/livia30/base.json docs/evals/livia30/candidate.json work/avaliacao-humana
```

Entregar ao avaliador apenas revisao/ e as evidências técnicas cegas.
Preservar o caderno e preencher a ficha. Pontuar apenas quando todas as
dimensões e vetos tiverem sido conferidos.

```bash
.venv/bin/python scripts/livia_blind.py score work/avaliacao-humana
```

Código 2 indica revisão inválida ou incompleta, 1 indica veto, 0 indica ficha
completa sem veto. Nenhum desses estados libera produção.
