#!/bin/zsh -f
# macOS launcher for the isolated checkout. Never stop a process by port alone.
set -eu
cd "${0:A:h:h}"
umask 077
export PATH=/usr/bin:/bin:/usr/sbin:/sbin
entry=.local/s3/A-operator.html
lock=.local/s3/operator.lock
action=${1:-abrir}

operator_pid() {
  local pid
  [[ -f "$lock" && ! -L "$lock" ]] || return 1
  pid=$(lsof -nP -t "$lock" 2>/dev/null) || return 1
  [[ "$pid" == <-> ]] || return 1
  [[ "$(ps -p "$pid" -o command=)" == *" -m rj_studio_ai.livia_local.pilot" ]] || return 1
  lsof -nP -a -p "$pid" -iTCP@127.0.0.1:4184 -sTCP:LISTEN -t >/dev/null || return 1
  print -r -- "$pid"
}

case "$action" in
  parar)
    if pid=$(operator_pid); then
      kill -TERM "$pid"
      for i in {1..50}; do
        if ! kill -0 "$pid" 2>/dev/null; then
          print 'Lívia local encerrada.'
          exit 0
        fi
        sleep 0.1
      done
      print -u2 'O processo ainda não encerrou. Confira o estado antes de reiniciar.'
      exit 1
    fi
    print 'Nenhuma sessão desta cópia identificada.'
    exit 0 ;;
  iniciar|abrir) ;;
  *) print -u2 'Use iniciar, abrir ou parar.'; exit 2 ;;
esac

if ! operator_pid >/dev/null; then
  [[ -x .venv/bin/python ]] || { print -u2 'Prepare a .venv conforme o relatório S3.'; exit 1; }
  env -i PATH="$PATH" .venv/bin/python -I - <<'PYTHON'
import subprocess
import sys

subprocess.Popen(
    [sys.executable, "-I", "-m", "rj_studio_ai.livia_local.pilot"],
    stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    start_new_session=True,
)
PYTHON
  for i in {1..60}; do
    if operator_pid >/dev/null; then break; fi
    sleep 0.15
  done
fi
if ! operator_pid >/dev/null || [[ ! -f "$entry" || -L "$entry" ]]; then
  print -u2 'Não foi possível confirmar a sessão. Verifique a porta 4184 e o diretório privado.'
  exit 1
fi
print 'Lívia em http://127.0.0.1:4184/ · entrada privada em .local/s3/A-operator.html'
if [[ "$action" == abrir ]]; then open "$entry"; fi
