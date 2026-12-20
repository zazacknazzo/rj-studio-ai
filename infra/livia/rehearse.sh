#!/usr/bin/env bash
# No network, no published port, no application or tunnel, ephemeral storage.
set -euo pipefail
umask 077
cd "${1:?backup directory}"
shasum -a 256 -c SHA256SUMS
tar -tf runtime.tar > /dev/null
image=postgres:17.7-bookworm@sha256:86e0b703649d7a792bd9243ee28afc9d8f7c6b2b5638077c9d6882d4d472bbfd
id=$(docker run -d --rm --network none --tmpfs /var/lib/postgresql/data -e POSTGRES_HOST_AUTH_METHOD=trust "$image")
trap 'docker stop "$id" >/dev/null' EXIT
for i in {1..60}; do
  if docker exec "$id" pg_isready -h 127.0.0.1 -U postgres >/dev/null; then break; fi
  sleep 1
done
# The initial role exists, retain ALTER ROLE and restore all permissions.
sed '/^CREATE ROLE postgres;$/d' cluster.sql | docker exec -i "$id" psql -X -q -v ON_ERROR_STOP=1 -U postgres >/dev/null
scratch=$(mktemp)
trap 'rm -f "$scratch"; docker stop "$id" >/dev/null' EXIT
docker exec "$id" pg_dumpall -U postgres > "$scratch"
digest() {
  sed -E '/^\\(un)?restrict /d' "$1" | shasum -a 256
}
[[ $(digest cluster.sql) == "$(digest "$scratch")" ]]
echo "Logical dump verified after isolated restore"
