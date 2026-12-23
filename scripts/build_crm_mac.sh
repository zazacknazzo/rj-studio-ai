#!/bin/bash
# Installs only a fresh, synthetic app. Never touch the Agenda runtime or a system PostgreSQL.
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
test "$(uname -m)" = arm64
library=$(osascript -e 'POSIX path of (path to library folder from user domain)')
runtime="${library}Application Support/Livia-Operacao-49"
shortcut="${1:-../Lívia V2 · Operação.app}"
test ! -e "$runtime" && test ! -L "$runtime" || { echo "Preserve a cópia existente."; exit 1; }
test ! -e "$shortcut" && test ! -L "$shortcut" || { echo "Preserve o atalho existente."; exit 1; }
test -x .venv/bin/python
.venv/bin/python scripts/livia_memory_model.py
mkdir -m 700 "$runtime"
mkdir -m 700 "$runtime"/{.local,scripts}
if [[ -n "${LIVIA_PG_NATIVE:-}" ]]; then
  # Optional, already compiled local 17.12 arm64 tree with vector 0.8.2.
  test -f "$LIVIA_PG_NATIVE/lib/postgresql/vector.dylib"
  cp -R "$LIVIA_PG_NATIVE" "$runtime/native"
else
  scratch=$(mktemp -d)
  (
    cd "$scratch"
    npm install --ignore-scripts --no-audit --no-fund @embedded-postgres/darwin-arm64@17.12.0-beta.19
    pg="$scratch/node_modules/@embedded-postgres/darwin-arm64"
    node "$pg/scripts/hydrate-symlinks.js"
    curl -fsSL --retry 2 https://ftp.postgresql.org/pub/source/v17.12/postgresql-17.12.tar.bz2 -o pg.tar.bz2
    echo '9cf136a703d8ee2f83465c43be4e9e8e7930c82b0bfba13be7e2537be769ac55  pg.tar.bz2' | shasum -a 256 -c -
    tar xf pg.tar.bz2
    (cd postgresql-17.12 && ./configure --without-icu --without-readline --without-zlib && make -j4 -C src/backend generated-headers)
    git clone --branch v0.8.2 --depth 1 https://github.com/pgvector/pgvector.git vector
    cd vector
    test "$(git rev-parse HEAD)" = cab9da72c04353f143bb06b42ab70a403daac64a
    cc -O2 -I"$scratch/postgresql-17.12/src/include" -Isrc -bundle -bundle_loader "$pg/native/bin/postgres" src/*.c -o "$pg/native/lib/postgresql/vector.dylib" -lm
    cp vector.control sql/vector--*.sql "$pg/native/share/postgresql/extension/"
    cp sql/vector.sql "$pg/native/share/postgresql/extension/vector--0.8.2.sql"
    cp -R "$pg/native" "$runtime/native"
  )
fi
openssl rand -hex 32 > "$runtime/.local/pg-owner"
"$runtime/native/bin/initdb" -U postgres -A scram-sha-256 -D "$runtime/data" \
  --pwfile="$runtime/.local/pg-owner" -E UTF8 --locale=C
cat >> "$runtime/data/postgresql.conf" <<'PG'
port=56459
listen_addresses='127.0.0.1'
unix_socket_directories=''
shared_buffers='32MB'
max_connections=30
PG
.venv/bin/python -m venv "$runtime/.venv"
"$runtime/.venv/bin/python" -m pip install -r requirements/ci.lock -r requirements/pilot.txt -r requirements/memory.txt playwright==1.66.1
cp -R .local/embeddings "$runtime/.local/"
rsync -a --exclude='__pycache__' src preview knowledge "$runtime/"
cp scripts/{livia_crm,livia_agenda,open_agenda,open_crm,livia_memory_rebuild}.py "$runtime/scripts/"
cat > "$runtime/Avaliação em 5 minutos.txt" <<'GUIA'
Lívia V2 · Avaliação em 5 minutos
Use somente dados fictícios. As respostas ficam na demonstração local.
1. Em Pendências, abra Bianca Ribeiro. Confira a sugestão, edite o texto
   e abra a Ficha. Volte à conversa para conferir o rascunho.
2. Assuma a conversa, responda e confira o histórico. Escolha Resolver.
   Verifique a pausa antes de escolher Devolver à Lívia.
3. Em Conversas, abra Carolina Martins e selecione Avaliar foto. Confira
   o pedido antes de registrar uma avaliação da equipe.
4. Abra a Agenda pela conversa. Confira a cliente e os horários disponíveis.
5. Em Início, escolha Simular mensagem e teste um novo pedido de horário.

Para testar Transferir, abra outra janela como a segunda operadora.
No Terminal, nesta pasta, execute
PYTHONPATH=src .venv/bin/python scripts/open_crm.py --role turno
GUIA
osacompile -o "$shortcut" scripts/crm-mac.applescript
codesign --force --sign - "$shortcut"
codesign --verify "$shortcut"
