#!/usr/bin/env bash
# Run from the dedicated installation. Destination must be new and private.
set -euo pipefail
umask 077
dest=${1:?absolute backup directory}
[[ $dest == /* && -f .local/pg-owner && -f compose.yaml ]]
mkdir -m 700 "$dest"
docker-compose stop panel
# On failure leave writers stopped for review.
docker-compose exec -T postgres pg_dumpall -U postgres > "$dest/cluster.sql"
COPYFILE_DISABLE=1 tar -cf "$dest/runtime.tar" .local src preview compose.yaml .env health.py Dockerfile backup.sh rehearse.sh
(cd "$dest" && shasum -a 256 cluster.sql runtime.tar > SHA256SUMS)
echo 'Backup complete. Writers remain stopped.'
