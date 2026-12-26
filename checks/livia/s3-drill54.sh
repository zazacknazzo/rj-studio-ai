#!/usr/bin/env bash
# Exercise S3 and certificate verification on loopback, with no cloud credentials.
set -euo pipefail
umask 077
[[ ${GITHUB_ACTIONS:-} == true && $EUID != 0 ]]
private=$(mktemp -d)
python3 -m venv "$private/env"
"$private/env/bin/python" -m pip install -q 'moto[server]==5.2.7'
openssl req -x509 -newkey rsa:2048 -days 1 -nodes -subj /CN=localhost \
  -addext "subjectAltName=IP:127.0.0.1" -keyout "$private/key" -out "$private/ca" 2>/dev/null
"$private/env/bin/moto_server" -H 127.0.0.1 -p 19054 -c "$private/ca" -k "$private/key" \
  >"$private/server.log" 2>&1 &
server=$!
trap 'kill "$server" 2>/dev/null || true' EXIT
url=https://127.0.0.1:19054
curl --fail --silent --show-error --retry 8 --retry-connrefused --retry-delay 1 \
  --cacert "$private/ca" "$url/" -o /dev/null
kill -0 "$server"
if curl -fs "$url/" -o /dev/null; then exit 1; fi
sudo env GITHUB_ACTIONS=true DRILL_CA="$private/ca" \
  bash "$GITHUB_WORKSPACE/checks/livia/release54.sh" "$GITHUB_WORKSPACE/checks/livia/seed54.py"
