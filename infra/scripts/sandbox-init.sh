#!/bin/sh
# gVisor (runsc) kurulumu ve Docker çalışma zamanı kaydı (ADR-042). Yalnızca sunucuda, root ile: make sandbox-init.
# Kaynak: gVisor'ın resmi apt deposu (imzalı). Kurulum sonrası: docker info | grep runsc
set -eu
if ! command -v runsc >/dev/null 2>&1; then
  apt-get update && apt-get install -y ca-certificates curl gnupg
  curl -fsSL https://gvisor.dev/archive.key | gpg --dearmor -o /usr/share/keyrings/gvisor-archive-keyring.gpg
  echo "deb [arch=$(dpkg --print-architecture) signed-by=/usr/share/keyrings/gvisor-archive-keyring.gpg] https://storage.googleapis.com/gvisor/releases release main" \
    > /etc/apt/sources.list.d/gvisor.list
  apt-get update && apt-get install -y runsc
fi
# Docker'a "runsc" çalışma zamanı (daemon.json birleştirilir; ağ yok kipinde ek seçenek gerekmez)
runsc install
systemctl restart docker
docker info --format '{{json .Runtimes}}' | grep -q runsc && echo "runsc hazır"
