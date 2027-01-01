#!/usr/bin/env sh
# An anonymous data volume exists only for the lifetime of this cold reader.
# Never open the immutable input as the server's data directory.
set -eu
umask 077
test "$(id -u)" = 999
test -f /source-data/backup_manifest
test ! -e /source-data/postmaster.pid
test "$(cat /source-data/PG_VERSION)" = 17
test -z "$(find /source-data -type l -print -quit)"
test -z "$(find /source-data/pg_tblspc -mindepth 1 -print -quit)"
target=/var/lib/postgresql/data/reader
mkdir -m 700 "$target"
cp -a /source-data/. "$target"
pg_verifybackup --quiet "$target" >/dev/null 2>&1
test ! -e "$target/standby.signal"
test ! -e "$target/recovery.signal"
# Values set by ALTER SYSTEM need a separate operator review.
if grep -Eq '^[[:space:]]*[^#[:space:]]' "$target/postgresql.auto.conf"; then exit 1; fi
printf '%s\n' 'local sameuser all scram-sha-256' > "$target/reader.hba"
exec postgres -D "$target" -h '' -p 5432 -k /socket \
   -c hba_file="$target/reader.hba" -c default_transaction_read_only=on \
   -c logging_collector=off -c log_min_messages=fatal -c log_min_error_statement=panic \
   -c archive_mode=off -c shared_preload_libraries= -c session_preload_libraries= \
   -c local_preload_libraries= -c autovacuum=off
