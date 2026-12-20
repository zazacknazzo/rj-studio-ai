#!/bin/zsh -f
# macOS launcher for the isolated checkout. Never stop a process by port alone.
set -eu
cd "${0:A:h:h}"
umask 077
export PATH=/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin
entry=.local/pilot/mail
lock=.local/pilot/operator.lock
action=${1:-abrir}

operator_pid() {
  local pid
  [[ -f "$lock" && ! -L "$lock" ]] || return 1
  pid=$(lsof -nP -t "$lock" 2>/dev/null) || return 1
  [[ "$pid" == <-> ]] || return 1
  [[ "$(ps -p "$pid" -o command=)" == *" -m rj_studio_ai.livia_pg" ]] || return 1
  lsof -nP -a -p "$pid" -iTCP@127.0.0.1:4185 -sTCP:LISTEN -t >/dev/null || return 1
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
  [[ -x .venv/bin/python ]] || { print -u2 'Prepare a .venv conforme o guia da Missão 1.'; exit 1; }
  [[ -f .local/pg-owner && ! -L .local/pg-owner ]] || { print -u2 'Falta a credencial local do banco.'; exit 1; }
  unset DOCKER_CONTEXT
  socket="$HOME/.docker/run/docker.sock"
  if [[ ! -S "$socket" ]]; then
    socket="$(.venv/bin/python -I -c 'import os,pwd; print(pwd.getpwuid(os.getuid()).pw_dir)')/.docker/run/docker.sock"
  fi
  export DOCKER_HOST="unix://$socket"
  if ! docker info >/dev/null 2>&1; then
    open -g -a Docker
    for i in {1..90}; do
      if docker info >/dev/null 2>&1; then break; fi
      sleep 1
    done
  fi
  docker-compose -f compose.pilot.yaml up -d --wait
  env -i PATH="$PATH" .venv/bin/python -I - <<'PYTHON'
import subprocess
import sys

subprocess.Popen(
    [sys.executable, "-I", "-m", "rj_studio_ai.livia_pg"],
    stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    start_new_session=True,
)
PYTHON
  for i in {1..280}; do
    if operator_pid >/dev/null; then break; fi
    sleep 0.15
  done
fi
if ! operator_pid >/dev/null || [[ ! -d "$entry" || -L "$entry" ]]; then
  print -u2 'Não foi possível confirmar a sessão. Verifique a porta 4185 e o diretório privado.'
  exit 1
fi
print 'Lívia em http://127.0.0.1:4185/ · caixa privada em .local/pilot/mail'
if [[ "$action" == abrir ]]; then open http://127.0.0.1:4185/; fi
