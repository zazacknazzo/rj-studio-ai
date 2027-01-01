#!/usr/bin/env sh
# Recompute the seal on the exact tree that will be opened. Never open the input in place.
set -eu
umask 077
export LC_ALL=C
test "$(id -u)" = 999
target=/var/lib/postgresql/data/reader
mkdir -m 700 "$target"
# Refuse links, special files and shared inodes on either side of the copy.
safe() {
  find "$1" \( ! -type f ! -type d -o -type f -links +1 \) -print -quit > /tmp/unexpected
  test ! -s /tmp/unexpected
}
safe /source-data
test -f /source-data/tribel.sha256
cp -a /source-data/. "$target"
cd "$target"
safe .
test "$(cat PG_VERSION)" = 17
for path in postmaster.pid recovery.signal standby.signal backup_label backup_manifest reader.hba; do
  test ! -e "$path"
done
find pg_tblspc -mindepth 1 -print -quit > /tmp/tablespaces
test ! -s /tmp/tablespaces
mv tribel.sha256 /tmp/expected
# Match source_files.cold_digest. Binary paths and empty directories are significant.
find . -type d -print0 > /tmp/directories
sort -z /tmp/directories > /tmp/manifest
printf '\000' >> /tmp/manifest
find . -type f -print0 > /tmp/files
sort -z /tmp/files > /tmp/sorted
xargs -0 sha256sum -z -- < /tmp/sorted >> /tmp/manifest
sum=$(sha256sum /tmp/manifest)
printf '%s\n' "${sum%% *}" > /tmp/checked.digest
cmp -s /tmp/checked.digest /tmp/expected
pg_controldata "$target" > /tmp/report
grep -Eq '^Database cluster state:[[:space:]]+shut down$' /tmp/report
# Values set by ALTER SYSTEM need a separate operator review.
test -f postgresql.auto.conf
if grep -Eq '^[[:space:]]*[^#[:space:]]' postgresql.auto.conf; then exit 1; fi
printf '%s\n' 'local sameuser all scram-sha-256' > "$target/reader.hba"
exec postgres -D "$target" -h '' -p 5432 -k /socket \
   -c hba_file="$target/reader.hba" -c default_transaction_read_only=on \
   -c logging_collector=off -c log_min_messages=fatal -c log_min_error_statement=panic \
   -c archive_mode=off -c shared_preload_libraries= -c session_preload_libraries= \
   -c local_preload_libraries= -c autovacuum=off
