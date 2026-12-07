#!/usr/bin/env bash
# GPU sunucusu ön kontrolü (docs/15 › Aşama 1). Hiçbir şeyi DEĞİŞTİRMEZ; yalnızca okur ve raporlar.
#   make gpu-preflight          (infra/ içinde, GPU sunucusunda)
# HATA varsa çıkış kodu 1: düzeltmeden sonraki aşamaya geçme. UYARI bilgi amaçlı, karar senin.
set -u
cd "$(dirname "$0")/.."

MODELS_DIR=${MODELS_DIR:-/data/models}
NEED_GB=${NEED_GB:-90}            # ağırlıklar ~51 GB + indirme önbelleği payı
errors=0; warns=0
ok()   { printf '  \033[32mOK\033[0m     %s\n' "$*"; }
warn() { printf '  \033[33mUYARI\033[0m  %s\n' "$*"; warns=$((warns+1)); }
fail() { printf '  \033[31mHATA\033[0m   %s\n' "$*"; errors=$((errors+1)); }
section() { printf '\n== %s\n' "$*"; }

section "İşletim sistemi"
. /etc/os-release 2>/dev/null || true
[[ "${ID:-}" == "ubuntu" && "${VERSION_ID:-}" == "24.04" ]] && ok "Ubuntu 24.04" || warn "Ubuntu 24.04 değil: ${PRETTY_NAME:-bilinmiyor} (docs/08 24.04 varsayar)"
ok "çekirdek $(uname -r)"
if systemctl is-enabled unattended-upgrades >/dev/null 2>&1; then
  warn "unattended-upgrades etkin: otomatik çekirdek güncellemesi NVIDIA modülünü bozabilir (sudo systemctl disable --now unattended-upgrades)"
else ok "unattended-upgrades kapalı"; fi
timedatectl show -p NTPSynchronized --value 2>/dev/null | grep -q yes && ok "saat eşitlenmiş (NTP)" || warn "NTP eşitlemesi doğrulanamadı"
mem_gb=$(awk '/MemTotal/ {printf "%d", $2/1024/1024}' /proc/meminfo)
(( mem_gb >= 64 )) && ok "RAM ${mem_gb} GB" || warn "RAM ${mem_gb} GB: model yüklemesi için ≥ 64 GB önerilir"

section "NVIDIA sürücüsü ve GPU"
if command -v nvidia-smi >/dev/null; then
  gpu=$(nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader 2>/dev/null)
  if [[ -z "$gpu" ]]; then fail "nvidia-smi çalışıyor ama GPU görünmüyor (sürücü/modül)"; else
    ok "GPU: $gpu"
    ok "sürücünün desteklediği CUDA: $(nvidia-smi | sed -n 's/.*CUDA Version: \([0-9.]*\).*/\1/p') (vLLM imajı uyumu: make gpu-pull)"
    n=$(nvidia-smi -L | wc -l); (( n == 1 )) && ok "1 GPU" || warn "$n GPU görünüyor: models.toml tek kart (device 0) varsayar"
    echo "$gpu" | grep -qi "H200" || warn "GPU H200 değil: bellek payları (models.toml gpu_share) yeniden hesaplanmalı"
    nvidia-smi -q | grep -q "Persistence Mode *: Enabled" && ok "persistence mode açık" \
      || warn "persistence mode kapalı (sudo systemctl enable --now nvidia-persistenced)"
  fi
else fail "nvidia-smi yok: veri merkezi sürücüsü kurulu değil"; fi
if systemctl list-unit-files 2>/dev/null | grep -q nvidia-fabricmanager; then
  systemctl is-active --quiet nvidia-fabricmanager && ok "nvidia-fabricmanager etkin" \
    || fail "nvidia-fabricmanager kurulu ama etkin değil (HGX/NVSwitch sistemde GPU kullanılamaz)"
else ok "fabricmanager yok (tek PCIe/NVL kartta gerekmez; HGX ise sürücüyle aynı sürüm kurulmalı)"; fi

section "Docker"
if command -v docker >/dev/null && docker info >/dev/null 2>&1; then
  ok "docker $(docker version --format '{{.Server.Version}}')"
  cv=$(docker compose version --short 2>/dev/null || echo 0)
  [[ "$(printf '%s\n2.20\n' "$cv" | sort -V | head -1)" == "2.20" ]] && ok "compose $cv" || fail "docker compose ≥ 2.20 gerekli ($cv)"
  docker info 2>/dev/null | grep -qi "nvidia" && ok "NVIDIA container runtime kayıtlı" \
    || fail "NVIDIA Container Toolkit yok/ayarlanmamış (nvidia-ctk runtime configure --runtime=docker)"
else fail "docker çalışmıyor ya da bu kullanıcı docker grubunda değil"; fi

section "Disk"
# GD: kök dizin root'un olmalı; model klasörü kök dosya sisteminin kendisi olmamalı (bind / bağlama hatası)
[[ "$(stat -c %u /)" == 0 ]] && ok "/ sahibi root" || fail "/ sahibi root değil: root olmayan kullanıcı üst dizinleri değiştirebilir (sudo chown root:root /; docs/15 › Adım 1)"
while read -r name size rota tran model; do
  kind=$([[ "$rota" == 0 ]] && { [[ "$tran" == nvme ]] && echo NVMe || echo SSD; } || echo "HDD (döner disk)")
  ok "disk /dev/$name $size $kind ${model:-}"
  [[ "$rota" == 1 ]] && warn "/dev/$name döner disk: model yükleme yavaş olur (27B ~30 GB okur); mümkünse SSD/NVMe"
done < <(lsblk -d -n -o NAME,SIZE,ROTA,TRAN,MODEL -e 7,11 2>/dev/null)
if [[ -d "$MODELS_DIR" ]]; then
  [[ / -ef "$MODELS_DIR" ]] && fail "$MODELS_DIR kök dosya sisteminin kendisi: konteynerler bütün diski görür (docs/15 › Adım 1)" || ok "$MODELS_DIR kök dosya sisteminden ayrı"
  free_gb=$(df -BG --output=avail "$MODELS_DIR" | tail -1 | tr -dc 0-9)
  (( free_gb >= NEED_GB )) && ok "$MODELS_DIR: ${free_gb} GB boş" || fail "$MODELS_DIR: ${free_gb} GB boş, en az ${NEED_GB} GB gerekli"
  [[ -w "$MODELS_DIR" ]] && ok "$MODELS_DIR yazılabilir" || fail "$MODELS_DIR bu kullanıcı için yazılabilir değil (bağlama noktasına değil, klasöre: docs/15 › Adım 1)"
  fs=$(df --output=fstype "$MODELS_DIR" | tail -1); ok "dosya sistemi $fs"
else fail "$MODELS_DIR yok (ayrı bölüm önerilir: docs/08)"; fi

section "Ağ ve araçlar"
for c in git make curl; do command -v $c >/dev/null && ok "$c var" || fail "$c yok (sudo bash gpu/install-host.sh)"; done
command -v python3 >/dev/null && python3 -c 'import sys; sys.exit(sys.version_info < (3, 11))' \
  && ok "python3 $(python3 -c 'import platform; print(platform.python_version())') (tomllib var)" \
  || fail "python3 ≥ 3.11 gerekli (models.toml okunur)"
python3 -c 'import venv, ensurepip' 2>/dev/null && ok "python3-venv var" || fail "python3-venv yok (sudo apt install python3-venv)"
curl -fsS -m 10 -o /dev/null https://huggingface.co/api/models/BAAI/bge-m3 && ok "huggingface.co erişilebilir (indirme için)" \
  || warn "huggingface.co'ya ulaşılamıyor: ağırlıkları başka makinede indirip rsync ile getir (docs/15 › 2b)"
for p in 8001 8003 8004 8005; do
  ss -ltn "sport = :$p" 2>/dev/null | grep -q LISTEN && fail "port $p dolu" || ok "port $p boş"
done

section "Yapılandırma"
if [[ -f .env.gpu ]]; then
  hip=$(sed -n 's/^HOST_IP=\([^ #]*\).*/\1/p' .env.gpu)
  [[ -n "$hip" ]] && ok ".env.gpu HOST_IP=$hip" || fail ".env.gpu içinde HOST_IP boş"
  [[ "$hip" == "127.0.0.1" ]] && ok "test aşaması: portlar yalnızca makinenin içine açık (erişim SSH tüneliyle)"
else fail ".env.gpu yok (cp .env.gpu.example .env.gpu; test aşamasında HOST_IP=127.0.0.1)"; fi
[[ -f models.toml && -f compose.gpu.models.yml ]] && ok "models.toml + compose.gpu.models.yml var" || fail "infra dosyaları eksik (paket eksik açılmış)"

printf '\nÖzet: %d hata, %d uyarı\n' "$errors" "$warns"
exit $(( errors > 0 ))
