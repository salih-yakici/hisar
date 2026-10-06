#!/usr/bin/env bash
# GPU sunucusu temel kurulumu (docs/15 › Adım 2). root ile: sudo bash infra/gpu/install-host.sh
# Yeniden çalıştırılabilir: her adım önce "zaten var mı" bakar. Kurduğu: temel paketler, Docker CE (resmî depo),
# NVIDIA Container Toolkit (resmî depo), nvidia-persistenced, unattended-upgrades kapatma.
# KURMADIĞI: NVIDIA sürücüsü — sürüm seçimi ve yeniden başlatma insan kararı (komutları sonda yazar).
set -euo pipefail

[[ $EUID -eq 0 ]] || { echo "root gerekli: sudo bash $0"; exit 1; }
TARGET_USER=${SUDO_USER:-}
. /etc/os-release
CODENAME=${UBUNTU_CODENAME:-$VERSION_CODENAME}
step() { printf '\n\033[1m== %s\033[0m\n' "$*"; }
note() { printf '   %s\n' "$*"; }
export DEBIAN_FRONTEND=noninteractive

step "1/6 Temel paketler"
apt-get update -qq
apt-get install -y -qq git make curl ca-certificates gnupg python3-venv jq pciutils >/dev/null
note "git make curl ca-certificates gnupg python3-venv jq pciutils hazır"

step "2/6 Otomatik güncellemeler"
if systemctl is-enabled unattended-upgrades >/dev/null 2>&1; then
  systemctl disable --now unattended-upgrades
  note "unattended-upgrades kapatıldı (otomatik çekirdek güncellemesi NVIDIA modülünü bozar)"
else note "zaten kapalı"; fi

step "3/6 Docker CE"
if dpkg -s docker.io >/dev/null 2>&1; then
  echo "DUR: Ubuntu'nun docker.io paketi kurulu; Docker CE ile çakışır."
  echo "     Üzerinde çalışan konteyner yoksa: apt-get remove -y docker.io docker-compose containerd runc"
  echo "     sonra bu betiği yeniden çalıştır."
  exit 1
fi
if ! command -v docker >/dev/null || ! docker compose version >/dev/null 2>&1; then
  install -m 0755 -d /etc/apt/keyrings
  curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
  chmod a+r /etc/apt/keyrings/docker.asc
  echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu $CODENAME stable" \
    > /etc/apt/sources.list.d/docker.list
  apt-get update -qq
  apt-get install -y -qq docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin >/dev/null
  note "Docker CE kuruldu"
else note "zaten kurulu"; fi
systemctl enable --now docker >/dev/null 2>&1
note "$(docker --version); compose $(docker compose version --short)"
if [[ -n "$TARGET_USER" && "$TARGET_USER" != root ]]; then
  if id -nG "$TARGET_USER" | grep -qw docker; then note "$TARGET_USER zaten docker grubunda"
  else usermod -aG docker "$TARGET_USER"; note "$TARGET_USER docker grubuna eklendi — oturumu kapatıp yeniden aç"; fi
fi

step "4/6 NVIDIA Container Toolkit"
if ! command -v nvidia-ctk >/dev/null; then
  curl -fsSL https://nvidia.github.io/libnvidia-container/gpgkey \
    | gpg --dearmor --yes -o /usr/share/keyrings/nvidia-container-toolkit-keyring.gpg
  curl -fsSL https://nvidia.github.io/libnvidia-container/stable/deb/nvidia-container-toolkit.list \
    | sed 's#deb https://#deb [signed-by=/usr/share/keyrings/nvidia-container-toolkit-keyring.gpg] https://#g' \
    > /etc/apt/sources.list.d/nvidia-container-toolkit.list
  apt-get update -qq
  apt-get install -y -qq nvidia-container-toolkit >/dev/null
  note "toolkit kuruldu"
else note "zaten kurulu ($(nvidia-ctk --version | head -1))"; fi
if docker info 2>/dev/null | grep -qi "runtimes:.*nvidia"; then note "Docker'da nvidia runtime kayıtlı"
else
  nvidia-ctk runtime configure --runtime=docker >/dev/null
  systemctl restart docker
  note "Docker'a nvidia runtime eklendi, Docker yeniden başlatıldı"
fi

step "5/6 NVIDIA sürücüsü"
driver_ok=0
if command -v nvidia-smi >/dev/null && nvidia-smi >/dev/null 2>&1; then
  note "$(nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv,noheader)"
  note "CUDA (sürücünün desteklediği): $(nvidia-smi | sed -n 's/.*CUDA Version: \([0-9.]*\).*/\1/p')"
  driver_ok=1
else
  note "SÜRÜCÜ YOK ya da yüklenmemiş. GPU: $(lspci | grep -i nvidia | head -1 || echo 'lspci NVIDIA görmüyor')"
fi

step "6/6 nvidia-persistenced"
if (( driver_ok )); then
  if systemctl list-unit-files | grep -q nvidia-persistenced; then
    systemctl enable --now nvidia-persistenced >/dev/null 2>&1 && note "etkin"
  else note "servis yok (sürücü paketiyle gelir)"; fi
else note "sürücü kurulunca yeniden çalıştır"; fi

echo
if (( driver_ok )); then
  echo "Bitti. Sonraki: (docker grubuna yeni eklendiysen oturumu kapat-aç) → docs/15 › Adım 3 (kodu çek)."
else
  cat <<'EOF'
Bitti, ancak SÜRÜCÜ GEREKLİ (docs/15 › Adım 2b). Elle:
  ubuntu-drivers list --gpgpu                       # önerilenleri listeler
  apt-get install -y nvidia-driver-<SÜRÜM>-server-open    # listedeki en yüksek -server-open (Hopper: açık modül)
  # HGX/NVSwitch sistemse (lspci'de NVSwitch görünür) aynı sürüm:  apt-get install -y nvidia-fabricmanager-<SÜRÜM>
  reboot
Açılınca: nvidia-smi → sonra bu betiği yeniden çalıştır (persistenced için).
EOF
  exit 2
fi
