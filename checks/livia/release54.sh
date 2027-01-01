#!/usr/bin/env bash
# Exercise two clean Compose projects on a disposable Linux runner only.
set -Eeuo pipefail
umask 077
[[ $EUID == 0 && ${GITHUB_ACTIONS:-} == true ]]
root=$(mktemp -d /tmp/drill54-XXXXXXXX)
export DOMAIN=agenda.example.test SITE=initial STATE="$root/initial" DRILL=1
export RESTIC_PASSWORD_FILE="$root/key"
export RESTIC_REPOSITORY=s3:https://127.0.0.1:19054/agenda-test
export SSL_CERT_FILE="${DRILL_CA:?}" AWS_DEFAULT_REGION=us-east-1
AWS_ACCESS_KEY_ID=$(openssl rand -hex 10)
AWS_SECRET_ACCESS_KEY=$(openssl rand -hex 24)
export AWS_ACCESS_KEY_ID AWS_SECRET_ACCESS_KEY
export REVISION
REVISION=$(cat REVISION)
openssl rand -hex 32 >"$RESTIC_PASSWORD_FILE"
restic init
python3 - <<'PY' >"$root/config"
import json,secrets
print(json.dumps(dict(origin="https://agenda.example.test",admin="admin@agenda.test",
    google_client_id="123-example.apps.googleusercontent.com",
    company="Figueira",smtp_from="mail@agenda.test",smtp_host="smtp.example.test",smtp_port=587,
    smtp_user="test",smtp_password=secrets.token_hex(),mfa_key=secrets.token_hex())))
PY
dc() { docker compose -p "$SITE" -f compose.yaml "$@"; }
trap 'echo "Drill failed at $LINENO" >&2; dc logs --tail=30 agenda postgres edge >&2 || true' ERR
./manage init "$root/config"
./manage backup
./manage unfreeze "$REVISION" "$DOMAIN"
dc stop agenda
dc run --rm --no-deps -T --entrypoint python agenda - <"$1"
dc up -d --wait agenda
digest() {
  local db
  db=$(head -1 "$STATE/online/db-$(basename "$STATE"/online/witness-* | cut -d- -f2)")
  dc exec -T -u postgres postgres psql -XAt -v ON_ERROR_STOP=1 -d "$db" -c \
    "SELECT row_to_json(r) FROM agenda_records r ORDER BY seq;
     SELECT row_to_json(r) FROM agenda_receipts r ORDER BY actor,operation" | sha256sum
  [[ $(dc exec -T -u postgres postgres psql -XAt -d "$db" -c \
    "SELECT count(*) FROM agenda_records WHERE kind='visits'") == 1 ]]
}
digest >"$root/before"
./manage backup
snapshot=$(cat "$STATE/snapshot")
restic check --read-data
dc run --rm --no-deps -T --entrypoint caddy edge validate --config /etc/caddy/Caddyfile
dc down
export SITE=recovered STATE="$root/recovered"
started=$SECONDS
./manage restore "$snapshot"
echo "Restore through application health: $((SECONDS-started))s"
test -f "$STATE/online/FREEZE"
digest >"$root/after"
cmp "$root/before" "$root/after"
dc kill agenda
dc up -d --wait agenda
digest >"$root/restart"
cmp "$root/before" "$root/restart"
if ./manage restore "$snapshot"; then exit 1; fi
# Loopback only. Exercise the same proxy directives with a local CA.
cp Caddyfile "$root/Caddyfile"
cp compose.yaml "$root/compose.yaml"
sed -i '/^{\$DOMAIN} {/a\    tls internal' Caddyfile
sed -i 's/"80:80","443:443"/"127.0.0.1:80:80","127.0.0.1:443:443"/' compose.yaml
dc up -d edge
for wait in {1..25}; do test -f "$STATE/tls/caddy/pki/authorities/local/root.crt" && break; sleep 1; done
probe() {
  curl -sS --noproxy '*' --resolve "$DOMAIN:443:127.0.0.1" --max-time 10 \
    --cacert "$STATE/tls/caddy/pki/authorities/local/root.crt" "https://$DOMAIN/$1" "${@:2}"
}
probe health -f
probe s1/style.css -fo /dev/null
probe api/context -f | python3 -c 'import json,sys; a=json.load(sys.stdin); assert a["online"] and a["team"] and not a["capture"]'
test "$(probe api/agenda -o /dev/null -w '%{http_code}')" = 401
test "$(probe laboratorio.html -o /dev/null -w '%{http_code}')" = 404
dc down
echo 'TLS, access, restart, receipts and encrypted S3 loopback restore OK'

# A separate, cold rehearsal of the connected backup layout. Reuse only
# disposable data. Never start a gateway or require any provider secret.
mv "$root/Caddyfile" "$root/compose.yaml" .
sha256sum -c SHA256SUMS
mkdir -m 700 "$STATE"/{approvals,linked,linked/access}
mv "$STATE/online" "$STATE/linked/profile"
mv "$STATE/linked/profile/db-control" "$STATE/linked/access/"
key=$(basename "$STATE"/linked/profile/witness-* | cut -d- -f2)
channel=lv_$(openssl rand -hex 12)
mkdir -m 700 -p "$STATE/linked/channels/$key"
echo "$channel" >"$STATE/linked/channels/$key/db-channel"
echo synthetic >"$STATE/linked/channels/$key/journal"
dc() { docker compose -p "$SITE" -f connected.yaml "$@"; }
dc --profile maintenance --profile publish config -q
dc run --rm --no-deps -T --entrypoint caddy edge validate --config /etc/caddy/connected.caddy --adapter caddyfile
dc up -d --wait postgres
dc exec -T -u postgres postgres psql -Xq -U postgres -d postgres -v ON_ERROR_STOP=1 <<SQL
CREATE ROLE $channel LOGIN;
CREATE DATABASE $channel;
SQL
dc exec -T -u postgres postgres psql -Xq -U postgres -d "$channel" -v ON_ERROR_STOP=1 \
  -c 'CREATE TABLE livia_channel(test int); INSERT INTO livia_channel VALUES(1);'
dc up --no-start --no-deps agenda
./manage backup
linked_snapshot=$(cat "$STATE/snapshot")
restic check --read-data
dc down
export SITE=linkedrestore STATE="$root/linkedrestore"
./manage restore-linked "$linked_snapshot"
test -f "$STATE/RESTORED"
test -f "$STATE/linked/access/FREEZE"
test -z "$(dc ps -q)"
if ./manage publish; then exit 1; fi
dc down
echo 'Three databases and journal restored cold, sending unavailable'
