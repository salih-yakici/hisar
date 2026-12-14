#!/bin/bash
# Docker'ın yayımladığı portlara sunucu güvenlik duvarı (ADR-035). ufw bu portları SÜZMEZ: Docker kendi
# iptables kurallarını ufw'den önce ekler. Kurallar DOCKER-USER zincirine, kendi HISAR-FW zincirimiz üzerinden
# yazılır; dış arayüzden gelen trafiğe ve GPU'da model köprüsünden dışarı giden trafiğe uygulanır (konteynerler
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
#                       burada, daraltma yalnızca bu kuralla) → yalnızca APP_HOST_IP. vLLM portları açık +
#                       beklemedeki modellerin (emekli hariç; gpu/model_states.py on_disk);
#                       model köprüsünden (MODELS_BRIDGE, gpu_compose.py ile aynı ad) dışarı yeni bağlantı yok (VS)
#
# Önce bütün değerler (ayar dosyası, adresler, models.toml portları) okunur, kurallar hesaplanır (chain_rules); zincir
# sonra TEK `iptables-restore --noflush` işlemiyle değişir: ya tamamen uygulanır ya hiç. Ayar eksikse ya da okunamazsa
# önceki kurallar olduğu gibi kalır, betik durur (GH). chain_rules komut ikamesinde ve `||` bağlamında koşar: içinde
# errexit yok; her hata noktası `|| die`. Betik source edilince komut koşmaz (testler kök olmadan; giriş en sonda).
set -euo pipefail
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
CHAIN=HISAR-FW
MODELS_BRIDGE=hisar-models   # compose.gpu.models.yml networks.models köprü adı (gpu_compose.py MODELS_BRIDGE)
UNIT=/etc/systemd/system/hisar-docker-firewall.service

die() { echo "HATA: $*" >&2; exit 1; }

env_get() {  # dosya anahtar [varsayılan]
  local v
  v=$(sed -n "s/^$2=\([^[:space:]#]*\).*/\1/p" "$1" | tail -1)
  echo "${v:-${3:-}}"
}

ext_if() { ip -4 route show default | awk '{print $5; exit}'; }

allow_only() {  # port "ip1,ip2" → stdout: kurallar + "# port ← kaynaklar"; liste boşsa kural yok, yalnızca UYARI satırı
  local port=$1 sources=$2 ip
  if [[ -z "$sources" ]]; then
    echo "# UYARI: $port herkese açık (kaynak listesi boş)"
    return 0
  fi
  for ip in ${sources//,/ }; do
    echo "-A $CHAIN -i $IF -p tcp -s $ip -m conntrack --ctorigdstport $port -j RETURN"
  done
  echo "-A $CHAIN -i $IF -p tcp -m conntrack --ctorigdstport $port -j DROP"
  echo "# $port ← $sources"
}

chain_rules() {  # <rol> → stdout: HISAR-FW kuralları ve "# …" özet satırları; yan etkisiz (iptables çağırmaz)
  # errexit yok (komut ikamesi, `||` bağlamı): her hata noktası açıkça `|| die`
  local role=$1 env port ports
  echo "-A $CHAIN -m conntrack --ctstate ESTABLISHED,RELATED -j RETURN"
  case "$role" in
    app)
      env="$HERE/.env"
      [[ -f "$env" ]] || die "$env yok"
      local proxies http tls loki
      proxies=$(env_get "$env" TRUSTED_PROXY_IPS) || die "$env okunamadı"
      http=$(env_get "$env" PROXY_PORT 8088) || die "$env okunamadı"
      tls=$(env_get "$env" PROXY_TLS_PORT 8443) || die "$env okunamadı"
      loki=$(env_get "$env" GPU_HOST_IP) || die "$env okunamadı"
      allow_only "$http" "$proxies"
      allow_only "$tls" "$proxies"
      allow_only 3100 "$loki"
      ;;
    gpu)
      env="$HERE/.env.gpu"
      [[ -f "$env" ]] || die "$env yok"
      local app
      app=$(env_get "$env" APP_HOST_IP) || die "$env okunamadı"
      [[ -n "$app" ]] || die ".env.gpu içinde APP_HOST_IP yok (uygulama sunucusunun IP'si)"
      # model konteynerleri dışarı yeni bağlantı açamaz; yanıtlar ilk kuraldan (ESTABLISHED) geçer. Köprü henüz
      # yoksa iptables adı metin olarak eşler, kural geçerlidir: sıra güvenlik duvarı → gpu-up
      echo "-A $CHAIN -i $MODELS_BRIDGE ! -o $MODELS_BRIDGE -j DROP"
      echo "# $MODELS_BRIDGE → dışarı yeni bağlantı yok (vLLM, VS)"
      # açık + beklemedeki modellerin portları (emekli hariç; beklemedeki model açılınca güvenlik duvarı turu gerekmez)
      ports=$(python3 "$HERE/gpu/model_states.py" ports on_disk "$HERE/models.toml") || die "models.toml okunamadı ($HERE/models.toml)"
      for port in $ports 9100 9400 12345; do
        allow_only "$port" "$app"
      done
      ;;
    *) die "rol app ya da gpu olmalı" ;;
  esac
  echo "-A $CHAIN -j RETURN"
}

apply() {  # <rol>: önce bütün kurallar, sonra tek iptables-restore (zincir boşaltılıp aynı işlemde doldurulur)
  local role=$1 rules jump=""
  IF=$(ext_if) || die "varsayılan rota okunamadı"
  [[ -n "$IF" ]] || die "varsayılan rota arayüzü bulunamadı"
  iptables -w 5 -L DOCKER-USER -n >/dev/null 2>&1 || die "DOCKER-USER zinciri yok (Docker çalışıyor mu?)"
  rules=$(chain_rules "$role") || die "kurallar hesaplanamadı; zincir değişmedi"
  iptables -w 5 -C DOCKER-USER -j "$CHAIN" 2>/dev/null || jump="-I DOCKER-USER 1 -j $CHAIN"
  printf '*filter\n:%s - [0:0]\n%s\n%s\nCOMMIT\n' "$CHAIN" "$rules" "$jump" | iptables-restore -w 5 --noflush \
    || die "iptables-restore başarısız; zincir değişmedi"
  echo "HISAR-FW ($role, dış arayüz $IF):"
  sed -n 's/^# /  /p' <<<"$rules"                     # özet aynı kurallardan (errexit'ten bağımsız)
}

install_unit() {  # <rol>: önce apply (başarısızsa birim yazılmaz), sonra açılışta yeniden uygulayan systemd birimi
  local role=$1
  apply "$role"
  cat > "$UNIT" <<EOF
[Unit]
Description=Hisar Docker port güvenlik duvarı (${role})
After=docker.service
Requires=docker.service

[Service]
Type=oneshot
RemainAfterExit=yes
ExecStart=/bin/bash $HERE/host/docker-firewall.sh apply ${role}

[Install]
WantedBy=multi-user.target
EOF
  systemctl daemon-reload && systemctl enable hisar-docker-firewall.service >/dev/null
  echo "systemd: hisar-docker-firewall.service etkin (açılışta yeniden uygulanır)"
}

main() {
  [[ $EUID -eq 0 ]] || die "root gerekli (sudo)"
  case "${1:-}" in
    apply) apply "${2:-}" ;;
    install) install_unit "${2:-}" ;;
    status) iptables -L "$CHAIN" -n -v --line-numbers 2>/dev/null || echo "$CHAIN zinciri yok" ;;
    remove)
      iptables -w 5 -D DOCKER-USER -j "$CHAIN" 2>/dev/null || true
      iptables -w 5 -F "$CHAIN" 2>/dev/null || true
      iptables -w 5 -X "$CHAIN" 2>/dev/null || true
      if [[ -f "$UNIT" ]]; then systemctl disable hisar-docker-firewall.service >/dev/null; rm -f "$UNIT"; systemctl daemon-reload; fi
      echo "kaldırıldı"
      ;;
    *) sed -n '/^# Önce bütün değerler/q; 2,$p' "${BASH_SOURCE[0]}"; exit 2 ;;
  esac
}

if [[ ${BASH_SOURCE[0]} == "$0" ]]; then main "$@"; fi
