#!/usr/bin/env bash
# Disposable Linux runner. Never connect to a pilot cluster or to a public channel.
set -Eeuo pipefail
umask 077
[[ ${GITHUB_ACTIONS:-} == true && ${RUNNER_ENVIRONMENT:-} == github-hosted ]]
[[ $(uname -sm) == "Linux x86_64" && $EUID != 0 ]]
: "${RUNNER_TEMP:?}" "${GITHUB_WORKSPACE:?}" "${TRIBEL_REVISION:?}"
package="$RUNNER_TEMP/tribel"
export STATE="$RUNNER_TEMP/tribel-migration" TRIBEL_SITE=app.tribel.test TRIBEL_HOOK=hooks.tribel.test
input="$RUNNER_TEMP/tribel-input"
station="$RUNNER_TEMP/tribel-station"
sender=tribel-v2-fixture
original="$RUNNER_TEMP/tribel-old-host"
checks="$RUNNER_TEMP/tribel-observations"
py="$GITHUB_WORKSPACE/work/venv/bin/python"
for location in "$STATE" "$input" "$station" "$GITHUB_WORKSPACE/.local" "$original" "$checks" "/run/lock/livia-$sender.lock"; do
  [[ ! -e $location && ! -L $location ]]
done
for target in "$sender" "$sender-app" "$sender-db"; do
  if docker inspect "$target" >/dev/null 2>&1; then exit 1; fi
done
mkdir -m 700 "$input" "$station"
cd "$package"
export REVISION=$(cat REVISION)
[[ $REVISION == "$TRIBEL_REVISION" ]]
digest=$(sha256sum SHA256SUMS | cut -d" " -f1)
manage() { sudo python3 -I "$package/manage.py" "$digest" "$STATE" "$@"; }
refuse() {
  if "$@" >/dev/null 2>&1; then echo "Guard did not stop $stage" >&2; return 1; fi
}
manage layout-local
project=$(sudo python3 -I -c 'import json,sys; print(json.load(open(sys.argv[1]))["project"])' "$STATE/layout.json")
[[ $project =~ ^tribel-[0-9a-f]{24}$ ]]
compose() { docker compose --env-file /dev/null -p "$project" -f "$package/compose.yaml" "$@"; }
cleanup() {
  local rc=$?
  trap - EXIT
  if ((rc!=0)); then
    echo "Failure in $stage"
    compose --profile '*' ps -a --format '{{.Service}} {{.State}} {{.Health}}' || true
  fi
  docker rm -fv "$sender" "$sender-app" "$sender-db" >/dev/null 2>&1 || true
  compose --profile '*' down -v >/dev/null 2>&1 || true
  exit "$rc"
}
stage=setup
trap cleanup EXIT
trap 'echo "Check failed in $stage near $LINENO" >&2' ERR
sudo cp -p "$RUNNER_TEMP/tribel-state/"{web,hooks}.json "$STATE/"
manage load
manage init
manage identity --out /transfer/id.json
manage freeze
sudo test -f "$STATE/home/FREEZE"
refuse manage import --out /transfer/missing.json
sudo test ! -e "$STATE/transfer/missing.json"
pgimage=$(compose config --format json | python3 -Ic 'import json,sys;print(json.load(sys.stdin)["services"]["postgres"]["image"])')

stage=seed
cd "$GITHUB_WORKSPACE"
mkdir -m 700 .local
openssl rand -hex 32 > .local/pg-owner
sudo install -m 600 -o 999 -g 999 .local/pg-owner "$input/owner"
sudo install -d -m 700 -o 0 -g 0 "$original" "$checks"
sudo install -d -m 700 -o 999 -g 999 "$input/source-data" "$original/db"
sudo install -m 600 -o 0 -g 0 "$package/REVISION" "$original/REVISION"
sudo install -m 600 -o 0 -g 0 /dev/null "/run/lock/livia-$sender.lock"
export PYTHONPATH=src:tests:checks/livia LIVIA_PG_TEST=1 LIVIA_WORKER_TEST=1 LIVIA_COMPOSE=0
export LIVIA_PG_PORT=56472
docker run -d --name "$sender" --label "org.tribel.fixture=$TRIBEL_REVISION" \
  -p "127.0.0.1:$LIVIA_PG_PORT:5432" -e POSTGRES_PASSWORD_FILE=/run/secrets/owner \
  -e 'POSTGRES_INITDB_ARGS=--locale=C --encoding=UTF8 --auth-host=scram-sha-256 --auth-local=trust' \
  -v "$input/owner:/run/secrets/owner:ro" -v "$input/source-data:/physical" "$pgimage" >/dev/null
for i in {1..40}; do
  if docker exec "$sender" pg_isready -q -U postgres -h 127.0.0.1; then break; fi
  sleep 1
done
docker exec "$sender" pg_isready -q -U postgres -h 127.0.0.1
TRIBEL_LAB_SOURCE=1 "$py" -m pytest -o addopts='' -q --tb=short checks/livia/seed_migration_v7.py
sudo test -s "$input/source-data/backup_manifest"
docker stop "$sender" >/dev/null
mv .local/pg-owner "$input/retired"
# Materialize the fictional databases before taking the final, cold image.
# Fixture teardown already removed them from the disposable seed container.
stage=old-host
sudo mv "$input/source-data/backup_manifest" "$checks/backup_manifest"
sudo cp -a "$input/source-data/." "$original/db/"
docker run -d --network none --name "$sender-db" --user 999:999 --entrypoint postgres \
  --label "com.docker.compose.project=$sender" --label com.docker.compose.service=postgres \
  -v "$original/db:/var/lib/postgresql/data" "$pgimage" -D /var/lib/postgresql/data \
  -h '' -k /tmp >/dev/null
for i in {1..60}; do
  if docker exec "$sender-db" pg_isready -q -U postgres -h /tmp; then break; fi
  sleep 1
done
docker exec "$sender-db" pg_isready -q -U postgres -h /tmp
docker stop --timeout 90 "$sender-db" >/dev/null
sudo cp -a "$input/origin" "$original/linked"
sudo cp -a "$input/linked.json" "$original/agenda.json"
# A stopped container with the same mount contract, never an actual V2 service.
docker run --network none --name "$sender-app" --entrypoint /bin/true \
  --label "com.docker.compose.project=$sender" --label com.docker.compose.service=agenda \
  --label "org.opencontainers.image.revision=$TRIBEL_REVISION" \
  -v "$original/linked:/app/.local/linked:ro" -v "$original/agenda.json:/run/secrets/agenda.json:ro" "$pgimage"
sudo python3 -I "$package/witness.py" "$original" "$sender" --cold "$checks/tribel.sha256"
sudo cp -a "$original/db" "$STATE/source-data"
sudo install -m 600 -o 999 -g 999 "$checks/tribel.sha256" "$STATE/source-data/tribel.sha256"
sudo cp -a "$input/"{origin,linked.json} "$STATE/"
sudo chown -R 10001:10001 "$STATE/origin" "$STATE/linked.json"
echo "Fictional connected source prepared and stopped."

stage=station
pick() { sudo cat "$STATE/transfer/$1" > "$station/$1"; }
give() { sudo install -o 10001 -g 10001 -m 600 "$station/$1" "$STATE/transfer/$2"; }
pick id.json
"$py" - "$station" <<'PY'
import json,sys
from pathlib import Path
folder=Path(sys.argv[1])
plan=json.loads((folder/'id.json').read_text())
plan.update(endpoint="https://ledger.tribel.test/v7",global_microbrl=120000)
(folder/"plan.json").write_text(json.dumps(plan))
PY
"$py" -m rj_studio_ai.tribel.station generate --plan "$station/plan.json" --target "$station/bundle"
give bundle/server/transition.pub transition.pub
manage pin --public /transfer/transition.pub

stage=invalid-copy
sudo mv "$STATE/source-data/tribel.sha256" "$STATE/missing"
refuse manage import --out /transfer/invalid.json
sudo test ! -e "$STATE/transfer/invalid.json"
sudo mv "$STATE/missing" "$STATE/source-data/tribel.sha256"
sudo install -m 600 -o 999 -g 999 /dev/null "$STATE/source-data/changed-fixture"
refuse manage import --out /transfer/modified.json
sudo test ! -e "$STATE/transfer/modified.json"
sudo mv "$STATE/source-data/changed-fixture" "$checks/changed-fixture"
sudo test ! -e "$STATE/source-socket/.s.PGSQL.5432"

stage=transfer
manage import --out /transfer/report.json
sudo test ! -e "$STATE/source-socket/.s.PGSQL.5432"
manage import --out /transfer/second.json
sudo cmp "$STATE/transfer/report.json" "$STATE/transfer/second.json"
manage cut-request --operation preview --out /transfer/request.json
pick report.json
pick request.json
stage=continuity
sudo mv "$checks/changed-fixture" "$original/db/changed-fixture"
refuse sudo python3 -I "$package/witness.py" "$original" "$sender" "$station/request.json" "$checks/refused.json"
sudo test ! -e "$checks/refused.json"
sudo mv "$original/db/changed-fixture" "$checks/withdrawn-fixture"
sudo python3 -I "$package/witness.py" "$original" "$sender" "$station/request.json" "$checks/anchor.json"
sudo cat "$checks/anchor.json" > "$station/anchor.json"
"$py" - "$station" "$TRIBEL_REVISION" <<'PY'
import hashlib,json,sys
from pathlib import Path
folder=Path(sys.argv[1])
raw=(folder/'report.json').read_bytes()
result=json.loads(raw)
counts=result['counts']
assert counts['visits']==2 and counts['blocks']==1 and counts['messages']==4
assert counts['revocations']==1 and counts['active']==4
assert result['used']>=result['estimated']>0
request=json.loads((folder/'request.json').read_bytes())
assert request['ticket']==result['proof'] and request['tenant']==result['tenant']
assert request['report']==hashlib.sha256(raw).hexdigest()
assert request['operation']=='preview'
form={k:request[k] for k in ('tenant','installation','command','operation','state','ticket')}
form["evidence"]=hashlib.sha256(raw).hexdigest()
form["origin_evidence"]=hashlib.sha256((folder/"anchor.json").read_bytes()).hexdigest()
form["origin_revision"]=sys.argv[2]
form["source_offline"]=True
(folder/'check.json').write_text(json.dumps(form))
PY
echo "Repeated cold import with two visits, one block, transcript, costs and revocation passed."

stage=review
"$py" -m rj_studio_ai.tribel.station sign-cut --station "$station/bundle/station" \
  --request "$station/request.json" --evidence "$station/report.json" --form "$station/check.json" \
  --origin-check "$station/anchor.json" --out "$station/signed.json"
give signed.json signed.json
manage cut-status --decision /transfer/signed.json | grep -F '"applied": false'
manage cut-apply --decision /transfer/signed.json | grep -F '"traffic": false'
refuse manage cut-apply --decision /transfer/signed.json
sudo mv "$STATE/origin" "$STATE/withheld"
manage cut-status --decision /transfer/signed.json | grep -F '"applied": true, "latest": true'
sudo mv "$STATE/withheld" "$STATE/origin"
sudo test ! -e "$STATE/source-socket/.s.PGSQL.5432"
sudo test -e "$STATE/origin/access/FREEZE"
sudo mv "$STATE/source-data/tribel.sha256" "$checks/accepted.sha256"
sudo cmp "$checks/accepted.sha256" "$checks/tribel.sha256"
sudo diff -qr "$original/db" "$STATE/source-data" >/dev/null
sudo mv "$checks/accepted.sha256" "$STATE/source-data/tribel.sha256"
sudo diff -qr "$input/origin" "$STATE/origin" >/dev/null
manage thaw
manage start
manage check
refuse manage worker
compose exec -T web python - <<'PY'
from pathlib import Path
from rj_studio_ai.tribel.storage import Storage
store=Storage(Path('/var/lib/tribel'))
with store.control() as db:
    assert not db.execute("SELECT 1 FROM channels").fetchone()
    assert not db.execute("SELECT 1 FROM sessions").fetchone()
    assert db.execute("SELECT state FROM transition_events WHERE origin_seal IS NOT NULL").fetchall()==[dict(state="preview")]
    rows=db.execute("SELECT id,state FROM tenants").fetchall()
    assert len(rows)==1 and rows[0]['state']=='trial'
with store.company(rows[0]['id']) as db:
    assert not db.execute("SELECT 1 FROM whatsapp_jobs").fetchone()
    assert db.execute("SELECT count(*) FROM whatsapp_entries").fetchone()==(4,)
    assert db.execute("SELECT mode,last_inbound,pending FROM whatsapp_threads").fetchall()==[('human',None,None)]
PY
echo "Only a signed preview opened. Original immutable. No traffic, jobs or sessions."
