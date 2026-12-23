#!/bin/bash
# Local demo only. Keep Documents file protection and witness checks intact.
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
runtime="$HOME/Library/Application Support/Livia-Agenda-45"
test -f .local/pg-owner
test -x .venv/bin/python
mkdir -p "$runtime"/{scripts,.local}
if [[ -e "$runtime/.local/pg-owner" ]]; then
  cmp -s .local/pg-owner "$runtime/.local/pg-owner"
else
  install -m 600 .local/pg-owner "$runtime/.local/pg-owner"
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
osacompile -o "../Lívia - Agenda.app" scripts/agenda-mac.applescript
codesign --force --sign - "../Lívia - Agenda.app"
codesign --verify "../Lívia - Agenda.app"
