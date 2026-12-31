#!/bin/bash
# Local demo only. Keep Documents file protection and witness checks intact.
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
runtime="$HOME/Library/Application Support/Livia-Agenda-46"
test -f .local/pg-owner
test -x .venv/bin/python
mkdir -p "$runtime"/{scripts,.local}
if [[ -e "$runtime/.local/pg-owner" ]]; then
  cmp -s .local/pg-owner "$runtime/.local/pg-owner"
else
  install -m 600 .local/pg-owner "$runtime/.local/pg-owner"
fi
# Local Apple Silicon demo, dedicated cluster. Never start or restart Docker.
test "$(uname -m)" = arm64
pg="$runtime/node_modules/@embedded-postgres/darwin-arm64"
if [[ ! -x "$pg/native/bin/pg_ctl" ]]; then
  npm install --prefix "$runtime" --ignore-scripts --no-fund --no-audit @embedded-postgres/darwin-arm64@17.12.0-beta.19
  node "$pg/scripts/hydrate-symlinks.js"
fi
if [[ ! -e "$runtime/data" ]]; then
  "$pg/native/bin/initdb" -U postgres -A scram-sha-256 -D "$runtime/data" \
    --pwfile="$runtime/.local/pg-owner" -E UTF8 --locale=C
  cat >> "$runtime/data/postgresql.conf" <<'PG'
port = 56447
listen_addresses = '127.0.0.1'
unix_socket_directories = ''
shared_buffers = '32MB'
max_connections = 40
PG
fi
# Independent Python environment for the Finder shortcut, no dependency on the clone.
if [[ ! -x "$runtime/.venv/bin/python" ]]; then
  .venv/bin/python -m venv "$runtime/.venv"
  "$runtime/.venv/bin/python" -m pip install -r requirements/ci.lock -r requirements/pilot.txt playwright==1.66.1
fi
for folder in src preview knowledge; do
  rsync -a --exclude='__pycache__' "$folder" "$runtime/"
done
cp scripts/{open_agenda,livia_agenda}.py "$runtime/scripts/"
osacompile -o "../Lívia - Agenda V2.app" scripts/agenda-mac.applescript
codesign --force --sign - "../Lívia - Agenda V2.app"
codesign --verify "../Lívia - Agenda V2.app"
