#!/usr/bin/env bash
set -euo pipefail
test "$(id -u)" = 0
# This file runs only inside the new, dedicated WSL distribution.
grep -qi microsoft /proc/sys/kernel/osrelease
test "$(uname -m)" = x86_64
. /etc/os-release
test "$ID" = ubuntu
test "$VERSION_ID" = 24.04
owner=/etc/livia-acer-owned
if test -e "$owner"; then
    test "$(cat "$owner")" = livia-acer-preparation-v1
else
    printf '%s\n' livia-acer-preparation-v1 > "$owner"
fi
# Resume a completed owned base without upgrading/reinstalling Docker.
if command -v docker >/dev/null && docker compose version --short >/dev/null 2>&1 \
    && test -f /etc/wsl.conf && grep -qx 'systemd=true' /etc/wsl.conf; then
    printf '%s\n' 'BASE_LINUX_EXISTENTE_PRESERVADA_SEM_WHATSAPP'
    exit 0
fi
export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get upgrade -y
apt-get install -y ca-certificates curl systemd systemd-sysv
install -m 0755 -d /etc/apt/keyrings
curl --fail --silent --show-error --location https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
chmod a+r /etc/apt/keyrings/docker.asc
cat > /etc/apt/sources.list.d/docker.sources <<'EOF'
Types: deb
URIs: https://download.docker.com/linux/ubuntu
Suites: noble
Components: stable
Architectures: amd64
Signed-By: /etc/apt/keyrings/docker.asc
EOF
apt-get update
apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
# Own distribution only; no other Linux installation or Windows file is replaced.
cat > /etc/wsl.conf <<'EOF'
[boot]
systemd=true

[interop]
enabled=true
appendWindowsPath=false
EOF
printf '%s\n' 'BASE_LINUX_PREPARADA_SEM_WHATSAPP'
