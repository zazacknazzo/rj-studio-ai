#!/usr/bin/env bash
# Only for ephemeral CI runners. Use ci_agenda.sh directly for native tests.
[[ "${GITHUB_ACTIONS:-}" == true ]] || exit 2
case "${1:-}" in core|v7) ;; *) exit 2 ;; esac
set -euo pipefail
umask 077
mkdir -m 700 .local
if [[ $1 == core ]]; then
  work/venv/bin/python scripts/livia_memory_model.py
  export LIVIA_SEMANTIC_TEST=1
fi
openssl rand -hex 32 > .local/pg-owner
export POSTGRES_PASSWORD="$(cat .local/pg-owner)"
docker run -d --rm --name agenda-ci -p "127.0.0.1:$LIVIA_PG_PORT:5432" \
  -e POSTGRES_PASSWORD pgvector/pgvector:0.8.2-pg17-bookworm
unset POSTGRES_PASSWORD
trap 'docker stop agenda-ci' EXIT
for attempt in {1..60}; do
  if docker exec agenda-ci pg_isready -h 127.0.0.1 -U postgres; then break; fi
  sleep 1
done
docker exec agenda-ci pg_isready -h 127.0.0.1 -U postgres
bash scripts/ci_agenda.sh work/venv/bin/python "$1"
