#!/usr/bin/env bash
# Disposable GitHub runner only. All domains are reserved and contacts are fictional.
set -Eeuo pipefail
umask 077
[[ ${GITHUB_ACTIONS:-} == true && ${RUNNER_ENVIRONMENT:-} == github-hosted ]]
[[ $(uname -sm) == "Linux x86_64" && $EUID != 0 ]]
: "${RUNNER_TEMP:?}"
package="$RUNNER_TEMP/tribel"
export STATE="$RUNNER_TEMP/tribel-state" TRIBEL_SITE=app.tribel.test TRIBEL_HOOK=hooks.tribel.test
[[ ! -e $STATE && ! -L $STATE ]]
cd "$package"
export REVISION=$(cat REVISION)
[[ $REVISION == "$TRIBEL_REVISION" ]]
digest=$(sha256sum SHA256SUMS | cut -d" " -f1)
image="tribel:$REVISION"
manage() { sudo python3 -I manage.py "$digest" "$STATE" "$@"; }
refuse() {
  if "$@" >/dev/null 2>&1; then echo 'Guard did not stop the operation' >&2; return 1; fi
}
manage layout-local
project=$(sudo python3 -I -c 'import json,sys; print(json.load(open(sys.argv[1]))["project"])' "$STATE/layout.json")
[[ $project =~ ^tribel-[0-9a-f]{24}$ ]]
compose() { docker compose --env-file /dev/null -p "$project" -f compose.yaml "$@"; }
cleanup() {
  local rc=$?
  trap - EXIT
  if ((rc!=0)); then
    echo "Failure in $stage"
    compose --profile '*' ps -a --format '{{.Service}} {{.State}} {{.Health}}' || true
  fi
  docker rm -f "$project-cold" >/dev/null 2>&1 || true
  compose --profile '*' down -v >/dev/null 2>&1 || true
  exit "$rc"
}
stage=setup
trap cleanup EXIT
trap 'echo "Check failed in $stage near $LINENO" >&2' ERR

# No secret material is created at build time or printed by the package.
sudo python3 -I - "$STATE" <<'PY'
from pathlib import Path
import json,os,secrets,sys
root=Path(sys.argv[1])
def put(name,data):
    p=root/name
    with p.open("xb") as f:
        f.write(data)
    p.chmod(0o600)
    os.chown(p,10001,10001)
hooks=dict(hook_origin="https://hooks.tribel.test")
web=dict(origin="https://app.tribel.test",admin="owner@tribel.test",
    google_client_id="111-fixture.apps.googleusercontent.com",admin_key=secrets.token_urlsafe(32),**hooks)
put("web.json",json.dumps(web).encode())
put("hooks.json",json.dumps(hooks).encode())
PY
refuse sudo python3 -I manage.py "$(printf '%064d' 0)" "$STATE" load
refuse manage layout-local
docker image rm "$image" >/dev/null
manage load
docker run --rm --read-only --network none --cap-drop ALL "$image" schema | cmp - SCHEMA.json
compose --profile '*' config --format json > "$RUNNER_TEMP/local.json"
compose -f connected.yaml -f watch.yaml --profile '*' config --format json > "$RUNNER_TEMP/internet.json"
python3 -I - "$RUNNER_TEMP" <<'PY'
from pathlib import Path
import json,sys
for plan in ('local','internet'):
    cfg=json.loads((Path(sys.argv[1])/(plan+'.json')).read_text())
    services=cfg['services']
    assert cfg['networks']['data']['internal'] and cfg['networks']['mail']['internal']
    edge=services['edge']
    assert all(p['host_ip']=='127.0.0.1' for p in edge['ports']) if plan=='local' else {str(p['published']) for p in edge['ports']}=={'80','443'}
    assert ('--alert-status' in services['observe']['command'])==(plan=='internet')
    assert set(services['hooks']['networks'])==set(services['prepare']['networks'])=={'data'}
    for name,service in services.items():
        assert (name=='edge')==bool(service.get('ports'))
        assert set(service['cap_drop'])=={'ALL'}
        if name in ('prepare','observe','worker','backup','alerts'):
            assert service['healthcheck']['test']==['CMD','python','-m','rj_studio_ai.tribel.started',name]
        if name=='postgres':
            continue
        if name=='reader':
            assert service['network_mode']=='none' and service['user']=='999:999'
            raw={m['target']:m for m in service['volumes']}
            assert set(raw)=={'/var/lib/postgresql/data','/reader.sh','/source-data','/socket'}
            assert raw['/source-data']['read_only']
            assert raw['/var/lib/postgresql/data']['type']=='volume'
            assert not raw['/var/lib/postgresql/data'].get('source')
            continue
        assert service['read_only'] and service['user']=='10001:10001'
        mounts={m['target']:m for m in service['volumes']}
        assert ('/app/.local/pg-owner' in mounts)==(name in ('prepare','migrate','setup'))
        if name=='migrate':
            assert mounts['/origin']['read_only'] and mounts['/source/.s.PGSQL.5432']['read_only']
            assert '/source-data' not in mounts
            assert set(service['networks'])=={'data'}
            assert service['environment']['LIVIA_INTERPRETATION']=='contextual'
        if name in ('alerts','edge'):
            assert '/var/lib/tribel' not in mounts and 'data' not in service['networks']
        if name in ('web','hooks','worker','observe','control','backup'):
            assert mounts['/var/lib/tribel']['read_only']
        assert all(m['type']=='bind' and not m.get('bind',{}).get('create_host_path',False) for m in mounts.values())
        if name in ('alerts','worker','backup','capture','operate','migrate','setup','control'):
            assert service.get('profiles')
PY

stage=initialization
manage init-db
# Resume between PostgreSQL preparation and application initialization.
sudo mv "$STATE/initializing.json" "$STATE/withheld"
refuse manage init
sudo mv "$STATE/withheld" "$STATE/initializing.json"
refuse compose run --no-deps --rm -T setup init --cluster tribel-111111111111111111111111
manage init
refuse manage init
refuse manage prepare-once
refuse manage backup-once --interval 60
refuse manage import --origin /elsewhere --out /transfer/not-authorized.json
refuse manage worker
refuse manage alerts
refuse manage backup
refuse manage test-alert
refuse compose run --no-deps --rm -T setup schema
manage start
manage check | grep -F '"excluded": ["alerts", "backup", "worker"]'
# Simulate a requested but missing service without enabling network effects.
printf 'requested\n' > "$RUNNER_TEMP/expected-fixture"
sudo install -m 600 -o root -g root "$RUNNER_TEMP/expected-fixture" "$STATE/expect-worker"
refuse manage check
manage stop-extra worker
manage check | grep -F '"missing": []'
refuse compose exec -T observe python -m rj_studio_ai.tribel.started prepare
refuse compose exec -T prepare python -m rj_studio_ai.tribel.started worker
[[ $(compose --profile '*' ps --status running --services | sort | xargs) == "edge hooks observe postgres prepare web" ]]
refuse manage freeze
sudo test ! -e "$STATE/home/FREEZE"
manage identity --out /transfer/identity.json
refuse manage identity --out /transfer/identity.json

stage=web
ca="$RUNNER_TEMP/tribel-ca.crt"
sudo cat "$STATE/certificates/caddy/pki/authorities/local/root.crt" > "$ca"
request() {
  local domain="$1" path="$2" status="$3"
  shift 3
  local response
  response=$(curl -sS --max-time 15 --noproxy '*' --cacert "$ca" --connect-to "$domain:443:127.0.0.1:18443" \
      -D "$RUNNER_TEMP/headers" -o "$RUNNER_TEMP/body" -w '%{http_code}' "$@" "https://$domain$path")
  [[ $response == "$status" ]] || { echo "Unexpected status $response, expected $status"; return 1; }
  ! grep -Eiq '^(server|x-tribel-proof):' "$RUNNER_TEMP/headers" || return 1
}
request "$TRIBEL_SITE" /api/ready 200 -H 'X-Tribel-Client: invalid' -H 'X-Forwarded-For: invalid'
grep -Fq '"ready":true' "$RUNNER_TEMP/body"
grep -Eiq '^cache-control: .*no-store' "$RUNNER_TEMP/headers"
request "$TRIBEL_SITE" /api/login 200
grep -Fq '"google":true' "$RUNNER_TEMP/body"
request "$TRIBEL_SITE" / 200
grep -Eiq '^content-security-policy:' "$RUNNER_TEMP/headers"
request "$TRIBEL_SITE" /sw.js 200
request "$TRIBEL_SITE" /manifest.webmanifest 200
request "$TRIBEL_SITE" /_internal/ready 404 -H 'X-Tribel-Client: 127.0.0.1'
request "$TRIBEL_SITE" /api/ready 403 -H 'Origin: https://other.test'
request "$TRIBEL_HOOK" /api/ready 404
request "$TRIBEL_HOOK" /_internal/ready 404
canary=$(printf '%064d' 112233445566)
request "$TRIBEL_HOOK" "/v7/whatsapp/$canary" 403 -H 'Content-Type: application/json' -H 'ycloud-signature: invalid' --data '{}'
if compose logs --no-color --no-log-prefix | grep -F "$canary" > /dev/null; then exit 1; fi

stage=signup
# The public service stays closed. Only this test process injects an in-memory mailbox.
compose exec -T web python - <<'PY'
from pathlib import Path
from uuid import uuid4
from fastapi.testclient import TestClient
from rj_studio_ai.tribel import http, storage, settings
import secrets,time,os
assert os.getuid()==10001 and not Path('/app/.local/pg-owner').exists()
base=Path('/var/lib/tribel')
assert not os.access(base,os.W_OK)
store=storage.Storage(base)
web="https://app.tribel.test"
conf=settings.Settings(origin=web,admin="owner@tribel.test",admin_key=secrets.token_urlsafe(32),registrations=True)
mail={}
with TestClient(http.create_app(store,conf,deliver=mail.__setitem__),base_url=web,headers={"Origin":web}) as user:
    def request(url,token=None,data=None):
        auth={"Authorization":"Bearer "+token} if token else {}
        res=user.get("/api/"+url,headers=auth) if data is None else user.post("/api/"+url,json=data,headers=auth)
        assert res.status_code==200,(url,res.status_code)
        return res.json()
    email="signup@example.test"
    challenge=request("login/email",data={"email":email})['challenge']
    token=request("login/code",data=dict(code=mail[email],challenge=challenge))['token']
    key=request("account/signup",token,dict(vertical="beleza",name="Atelie Teste",operation=uuid4().hex))['id']
    for _ in range(40):
        with store.control() as db:
            row=db.execute("SELECT state,failures FROM tenants WHERE id=%s",(key,)).fetchone()
            assert not row['failures']
            if row["state"]=="trial":
                break
        time.sleep(1)
    else:
        raise TimeoutError
    active=request("account/enter",token,dict(company=key))["token"]
    assert request("agenda",active)["customers"]==[]
    assert not request("inbox",active)
    with store.control() as db:
        assert not db.execute("SELECT 1 FROM channels").fetchone()
        assert db.execute("SELECT count(*) AS n FROM verticals WHERE enabled").fetchone()["n"]==1
        assert db.execute("SELECT web,hooks FROM observed_minutes ORDER BY minute DESC LIMIT 1").fetchone()==dict(web=True,hooks=True)
PY
echo "Private TLS, app, verified fixture, provisioner, monitor and containment passed."

stage=maintenance
manage drain
sudo mv "$STATE/web.json" "$STATE/web.paused"
sudo mv "$STATE/pg-owner" "$STATE/owner.paused"
mv tribel.tar.gz withheld.tar.gz
refuse manage check
manage status
manage stop
sudo mv "$STATE/web.paused" "$STATE/web.json"
sudo mv "$STATE/owner.paused" "$STATE/pg-owner"
mv withheld.tar.gz tribel.tar.gz
manage prepare-once
manage freeze
refuse manage start
refuse manage upgrade
sudo test -f "$STATE/home/FREEZE"
manage thaw
manage start
manage check
request "$TRIBEL_SITE" /api/ready 200
echo "Cold barrier, refused upgrade and restarted image passed."

stage=custody
# Distinct mounts for repository, choice, offline escrow, exchange and empty receiver.
fixture="$RUNNER_TEMP/tribel-proof"
[[ ! -e $fixture && ! -L $fixture ]]
sudo python3 -I - "$STATE" "$fixture" <<'PY'
from pathlib import Path
import secrets,os,sys,json
source,root=map(Path,sys.argv[1:])
root.mkdir(mode=0o700)
for name in ('repo','copies','inbox','socket','db','dest','client'):
    p=root/name
    p.mkdir(mode=0o700)
    uid=999 if name in ('socket','db') else 10001
    os.chown(p,uid,uid)
password=secrets.token_hex(32).encode()
for name,value in {
    'escrow':(source/'home/key').read_bytes(),
    'vault-pass':secrets.token_hex(32).encode(),
    'pg-owner':password,'pg-recovery':password,
    'vault.json':json.dumps(dict(repository='/vault',password_file='/run/tribel/vault-pass')).encode()
}.items():
    p=root/name
    with p.open('xb') as f:
        f.write(value)
    p.chmod(0o600)
    uid=999 if name=='pg-recovery' else 10001
    os.chown(p,uid,uid)
PY
mounts=(-v "$fixture/repo:/vault" -v "$fixture/vault-pass:/run/tribel/vault-pass:ro"
        -v "$fixture/vault.json:/run/tribel/vault.json:ro")
safe=(--rm --read-only --cap-drop ALL --security-opt no-new-privileges --tmpfs /tmp:rw,nosuid,noexec,nodev,size=64m,mode=1777)
docker run "${safe[@]}" --network none "${mounts[@]}" --entrypoint restic "$image" \
  --no-cache --repo /vault --password-file /run/tribel/vault-pass init >/dev/null
online=(--network "${project}_data" -v "$STATE/home:/var/lib/tribel:ro" -v "$STATE/spool:/var/lib/spool")
docker run "${safe[@]}" "${online[@]}" "${mounts[@]}" -v "$fixture/copies:/selection" "$image" \
  backup --out /selection/reference.json | grep -F '"companies": 1'
choice=(-v "$fixture/copies:/selection:ro" -v "$fixture/escrow:/custody/key:ro")
shared=(--choice /selection/reference.json --escrow /custody/key --exchange /inbox/entry)
docker run "${safe[@]}" --network none "${mounts[@]}" "${choice[@]}" \
  -v "$fixture/inbox:/inbox" "$image" fetch "${shared[@]}"
sudo test -e "$fixture/inbox/entry/ready.json"

stage=recovery
pgimage=$(compose config --format json | python3 -Ic 'import json,sys;print(json.load(sys.stdin)["services"]["postgres"]["image"])')
pg=(--user 999:999 --network none -v "$fixture/db:/var/lib/postgresql/data" --cap-drop ALL)
docker run --rm "${pg[@]}" -v "$fixture/pg-recovery:/run/secrets/owner:ro" \
  --entrypoint initdb "$pgimage" -D /var/lib/postgresql/data --locale=C --encoding=UTF8 \
  -U postgres -A scram-sha-256 --pwfile=/run/secrets/owner >/dev/null
docker run -d --name "$project-cold" "${pg[@]}" -v "$fixture/socket:/socket" \
  --entrypoint postgres "$pgimage" -D /var/lib/postgresql/data -c listen_addresses= \
  -c unix_socket_directories=/socket -c log_min_messages=fatal -c log_min_error_statement=panic >/dev/null
for i in $(seq 1 40); do
  [[ $(docker inspect --format '{{.State.Running}}' "$project-cold") == true ]]
  if docker exec "$project-cold" pg_isready -q -U postgres -h /socket; then break; fi
  sleep 1
done
docker exec "$project-cold" pg_isready -U postgres -h /socket
# Only the socket file crosses into the private client directory, never PGDATA.
docker run "${safe[@]}" --network none -e LIVIA_COMPOSE=0 "${choice[@]}" \
  -v "$fixture/client:/socket" -v "$fixture/socket/.s.PGSQL.5432:/socket/.s.PGSQL.5432:ro" \
  -v "$fixture/dest:/destination" \
  -v "$fixture/pg-owner:/app/.local/pg-owner:ro" -v "$fixture/inbox:/inbox:ro" \
  "$image" restore "${shared[@]}" --socket /socket --target /destination/result | grep -F '"quarantined": true'
sudo test ! -e "$fixture/dest/result/key"
sudo test -e "$fixture/dest/result/QUARANTINE"
sudo test -e "$fixture/dest/result/FREEZE"
docker run "${safe[@]}" "${online[@]}" "${mounts[@]}" \
  -v "$fixture/dest/result/proof.json:/proof.json:ro" "$image" record-drill --proof /proof.json | grep -F '"external": false'
manage check
echo "Restic round trip in distinct, offline PostgreSQL passed. Local custody only."
