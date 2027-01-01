#!/usr/bin/env bash
# Run only against a disposable local cluster initialized for the test suite.
set -euo pipefail
python="${1:?Pass the Python executable}"
: "${LIVIA_PG_PORT:?Use the port of a disposable PostgreSQL instance}"
export LIVIA_COMPOSE=0 LIVIA_PG_TEST=1 LIVIA_WORKER_TEST=1
"$python" - <<'PY'
import psycopg
from rj_studio_ai.livia_pg import cluster
assert cluster.LOCAL["host"] == "127.0.0.1"
with cluster.owner() as db:
    assert db.execute(
        "SELECT 1 FROM pg_available_extensions WHERE name='vector'"
    ).fetchone(), "pgvector is required"
    print("PostgreSQL", db.info.server_version, "psycopg", psycopg.__version__)
PY
mkdir -p work
core=(
  tests/test_integracao49.py tests/test_catalog52.py tests/test_crm52.py tests/test_crm.py tests/test_care_tasks.py tests/test_memory*.py
  tests/test_agenda*.py tests/test_google_login.py tests/test_pg_identity.py
  tests/test_luna_*.py tests/test_luna87*.py tests/test_turno54*.py tests/test_crm_booking60.py
  tests/test_pg_turn.py tests/test_pg_product.py tests/test_pg_catalog.py
  tests/test_pg_pilot.py::test_migrate_in_place tests/test_pg_pilot.py::test_fixture_respects_budget_rollover
)
v7=(tests/test_tribel_*.py checks/livia/migration_v7.py checks/livia/booking_v7.py)
case "${2:-all}" in
  core) suite=("${core[@]}") ;;
  v7) suite=("${v7[@]}") ;;
  all) suite=("${core[@]}" "${v7[@]}") ;;
  *) exit 2 ;;
esac
if [[ "${2:-all}" != core ]]; then
  # One full group covers agenda-only competition, opt-out and confirmation.
  # Keep the timed hundred-company exercise separate from shared CI runners.
  export LIVIA_CAPACITY_TEST=1 TRIBEL_LAB_COUNT=10 TRIBEL_LAB_WORKERS=8
  export TRIBEL_LAB_MODEL_MS=0 TRIBEL_LAB_INTERVAL_MS=0
fi
export PYTHONPATH="src:tests:checks/livia${PYTHONPATH:+:$PYTHONPATH}"
"$python" -m pytest --junitxml=work/agenda.xml -ra "${suite[@]}"
"$python" - <<'PY'
from xml.etree import ElementTree
cases = ElementTree.parse("work/agenda.xml").findall(".//testcase")
if not cases or any(case.find("skipped") is not None for case in cases):
    raise SystemExit("Agenda CI requires all selected tests to run")
print(len(cases), "tests executed without skips")
PY
