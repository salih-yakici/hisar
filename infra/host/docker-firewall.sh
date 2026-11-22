#!/bin/bash
# Docker'ın yayımladığı portlara sunucu güvenlik duvarı (ADR-035). ufw bu portları SÜZMEZ: Docker kendi
# iptables kurallarını ufw'den önce ekler. Kurallar Docker'ın kullanıcıya ayırdığı DOCKER-USER zincirine,
# kendi HISAR-FW zincirimiz üzerinden yazılır; yalnızca dış arayüzden gelen trafiğe uygulanır (konteynerler
# arası trafik etkilenmez). Port, Docker'ın çevirisinden ÖNCEKİ hedef porttur (conntrack ctorigdstport).
#
#   sudo bash host/docker-firewall.sh apply   app|gpu    kuralları kur (idempotent)
#   sudo bash host/docker-firewall.sh install app|gpu    kur + açılışta yeniden uygula (systemd)
#   sudo bash host/docker-firewall.sh status             zinciri göster
#   sudo bash host/docker-firewall.sh remove             zinciri ve systemd birimini kaldır
#
# app (infra/.env):     PROXY_PORT, PROXY_TLS_PORT → yalnızca TRUSTED_PROXY_IPS (WAF/LB; boşsa herkese açık)
#                       3100 (Loki) → yalnızca GPU_HOST_IP
# gpu (infra/.env.gpu): vLLM + izleme portları (9100 node, 9400 dcgm, 12345 Alloy — hata ayıklama arayüzü de
#                       burada, daraltma yalnızca bu kuralla) → yalnızca APP_HOST_IP
set -euo pipefail
HERE=$(cd "$(dirname "$0")/.." && pwd)
CHAIN=HISAR-FW
UNIT=/etc/systemd/system/hisar-docker-firewall.service

die() { echo "HATA: $*" >&2; exit 1; }
[[ $EUID -eq 0 ]] || die "root gerekli (sudo)"

env_get() {  # dosya anahtar [varsayılan]
  local v
  v=$(sed -n "s/^$2=\([^[:space:]#]*\).*/\1/p" "$1" | tail -1)
  echo "${v:-${3:-}}"
}

ext_if() { ip -4 route show default | awk '{print $5; exit}'; }

allow_only() {  # port "ip1,ip2"  → yalnızca bu kaynaklar; liste boşsa porta dokunulmaz
  local port=$1 sources=$2 ip
  [[ -n "$sources" ]] || { echo "  UYARI: $port için kaynak listesi boş — herkese açık bırakıldı"; return; }
  for ip in ${sources//,/ }; do
    iptables -A "$CHAIN" -i "$IF" -p tcp -s "$ip" -m conntrack --ctorigdstport "$port" -j RETURN
  done
  iptables -A "$CHAIN" -i "$IF" -p tcp -m conntrack --ctorigdstport "$port" -j DROP
  echo "  $port ← $sources"
}

apply() {
  local role=$1
  IF=$(ext_if); [[ -n "$IF" ]] || die "varsayılan rota arayüzü bulunamadı"
  iptables -L DOCKER-USER -n >/dev/null 2>&1 || die "DOCKER-USER zinciri yok (Docker çalışıyor mu?)"
  iptables -N "$CHAIN" 2>/dev/null || iptables -F "$CHAIN"
  iptables -C DOCKER-USER -j "$CHAIN" 2>/dev/null || iptables -I DOCKER-USER 1 -j "$CHAIN"
  iptables -A "$CHAIN" -m conntrack --ctstate ESTABLISHED,RELATED -j RETURN
  echo "HISAR-FW ($role, dış arayüz $IF):"
  case "$role" in
    app)
      local env="$HERE/.env"; [[ -f "$env" ]] || die "$env yok"
      local proxies; proxies=$(env_get "$env" TRUSTED_PROXY_IPS)
      allow_only "$(env_get "$env" PROXY_PORT 8088)" "$proxies"
      allow_only "$(env_get "$env" PROXY_TLS_PORT 8443)" "$proxies"
      allow_only 3100 "$(env_get "$env" GPU_HOST_IP)"
      ;;
    gpu)
      local env="$HERE/.env.gpu"; [[ -f "$env" ]] || die "$env yok"
      local app; app=$(env_get "$env" APP_HOST_IP)
      [[ -n "$app" ]] || die ".env.gpu içinde APP_HOST_IP yok (uygulama sunucusunun IP'si)"
      local port
      for port in $(python3 -c "import tomllib; print(' '.join(str(m['port']) for m in tomllib.load(open('$HERE/models.toml','rb'))['vllm']['models'].values()))") 9100 9400 12345; do
        allow_only "$port" "$app"
      done
      ;;
    *) die "rol app ya da gpu olmalı" ;;
  esac
  iptables -A "$CHAIN" -j RETURN
}

case "${1:-}" in
  apply) apply "${2:-}" ;;
  install)
    apply "${2:-}"
    cat > "$UNIT" <<EOF
[Unit]
Description=Hisar Docker port güvenlik duvarı (${2})
After=docker.service
Requires=docker.service

[Service]
Type=oneshot
RemainAfterExit=yes
ExecStart=/bin/bash $HERE/host/docker-firewall.sh apply ${2}

[Install]
WantedBy=multi-user.target
EOF
    systemctl daemon-reload && systemctl enable hisar-docker-firewall.service >/dev/null
    echo "systemd: hisar-docker-firewall.service etkin (açılışta yeniden uygulanır)"
    ;;
  status) iptables -L "$CHAIN" -n -v --line-numbers 2>/dev/null || echo "$CHAIN zinciri yok" ;;
  remove)
    iptables -D DOCKER-USER -j "$CHAIN" 2>/dev/null || true
    iptables -F "$CHAIN" 2>/dev/null || true
    iptables -X "$CHAIN" 2>/dev/null || true
    if [[ -f "$UNIT" ]]; then systemctl disable hisar-docker-firewall.service >/dev/null; rm -f "$UNIT"; systemctl daemon-reload; fi
    echo "kaldırıldı"
    ;;
  *) sed -n '2,15p' "$0"; exit 2 ;;
esac
