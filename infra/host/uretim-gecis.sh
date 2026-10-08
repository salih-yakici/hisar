#!/bin/bash
# Uygulama sunucusunu üretime geçir (ADR-035, docs/16). UYGULAMA SUNUCUSUNDA, depo kökünden bağımsız çalışır:
#   bash ~/hisar/infra/host/uretim-gecis.sh
# Bilinen değerler aşağıda; bilinmeyenler (ACME e-postası, WAF IP'leri, SMTP) sorulur. Parolalar ekrana yazılmaz.
# Sertifika önce Let's Encrypt STAGING'den alınır (tarayıcı güvenmez); doğrulanınca docs/16 › Adım 3.
set -euo pipefail
INFRA=$(cd "$(dirname "$0")/.." && pwd)
cd "$INFRA"

APP_IP=172.16.225.10
GPU_IP=172.16.225.20
DOMAIN=bulutpark.com
PORTAL=hisarportal.$DOMAIN
API=hisarapi.$DOMAIN
OPS=hisarops.$DOMAIN
GIRIS=hisargiris.$DOMAIN

adim() { echo; echo "=================== $* ==================="; }
ask() {  # değişken soru [varsayılan]
  local v; read -r -p "$2${3:+ [$3]}: " v; printf -v "$1" '%s' "${v:-${3:-}}"
}
ask_secret() { local v; read -r -s -p "$2: " v; echo; printf -v "$1" '%s' "$v"; }
set_env() {  # .env'de anahtarı değiştir ya da ekle (değer özel karakter içerebilir; ekrana basılmaz)
  KEY="$1" VAL="$2" python3 - <<'PY'
import os, re
from pathlib import Path
p = Path(".env"); key, val = os.environ["KEY"], os.environ["VAL"]
# Compose .env: boşluktan sonraki # yorum sayılır, $ değişken açılır. Böyle bir değer tek tırnağa alınır
# (Compose tek tırnakta hiçbir şeyi yorumlamaz); tek tırnağın kendisi orada kaçışsız yazılamaz.
if re.search(r"""[\s#$"'\\`]""", val):
    if "'" in val:
        raise SystemExit(f"HATA: {key} tek tırnak (') içeremez; değeri değiştirip yeniden çalıştır")
    val = f"'{val}'"
lines = p.read_text(encoding="utf-8").splitlines()
pat = re.compile(rf"^{re.escape(key)}=")
hit = [i for i, l in enumerate(lines) if pat.match(l)]
if hit:
    lines[hit[-1]] = f"{key}={val}"
    for i in reversed(hit[:-1]): del lines[i]
else:
    lines.append(f"{key}={val}")
p.write_text("\n".join(lines) + "\n", encoding="utf-8")
PY
}
show() { echo "  $1=$2"; set_env "$1" "$2"; }

adim "Bilgiler"
echo "Alanlar: $PORTAL, $API, $GIRIS, $OPS  →  $APP_IP"
ask ACME_EMAIL "Let's Encrypt e-postası (sertifika uyarıları)"
ask TRUSTED_PROXY_IPS "WAF / yük dengeleyicinin iç IP'leri (virgülle; bilinmiyorsa boş)"
ask TRUSTED_PROXY_MODE "WAF modu: headers (TLS'i WAF açar) | proxy (L4 geçiş)" headers
ask SMTP_HOST "SMTP sunucusu"
ask SMTP_PORT "SMTP portu (587 STARTTLS, 465 SSL)" 587
ask SMTP_USER "SMTP kullanıcısı (kimlik doğrulama yoksa boş)"
SMTP_PASSWORD=""
[[ -n "$SMTP_USER" ]] && ask_secret SMTP_PASSWORD "SMTP parolası"
ask SMTP_FROM_ADDR "Gönderen adresi" "noreply@$DOMAIN"
ask ALERT_TO "Alarm e-postalarının gideceği adres"

adim "Son sürüm"
git -C "$INFRA/.." pull
git -C "$INFRA/.." log --oneline -1

adim ".env yedeği ve üretim ayarları"
cp .env ".env.yedek-$(date +%Y%m%d-%H%M)"
show HISAR_ENV prod
show COMPOSE_PROFILES ""
show PROXY_BIND $APP_IP
show PROXY_PORT 80
show PROXY_TLS_PORT 443
show PORTAL_HOST $PORTAL;  show PORTAL_ORIGIN https://$PORTAL
show API_HOST $API;        show API_ORIGIN https://$API
show OPS_HOST $OPS;        show OPS_ORIGIN https://$OPS
show KC_HOST $GIRIS;       show KC_HOSTNAME https://$GIRIS
show KC_COMMAND start
show TRAEFIK_STATIC traefik.prod.yml
show TRAEFIK_ENTRYPOINT websecure
show ACME_EMAIL "$ACME_EMAIL"
show ACME_CA staging
show TRUSTED_PROXY_IPS "$TRUSTED_PROXY_IPS"
show TRUSTED_PROXY_MODE "$TRUSTED_PROXY_MODE"
show SESSION_COOKIE_SECURE true
show GRAFANA_COOKIE_SECURE true
show OPS_ALLOWED_IPS "0.0.0.0/0,::/0"
show LOKI_BIND $APP_IP
show GPU_HOST_IP $GPU_IP
for k in MCP_DEV_HOSTS SSO_DEV_HOSTS SSO_DEV_DOMAINS; do show $k ""; done
# SMTP: portal, Keycloak, alarmlar aynı kurum sunucusundan; TLS zorunlu
show SMTP_HOST "$SMTP_HOST";  show SMTP_PORT "$SMTP_PORT"
show KC_SMTP_HOST "$SMTP_HOST"; show KC_SMTP_PORT "$SMTP_PORT"
if [[ "$SMTP_PORT" == 465 ]]; then show SMTP_SSL true; show SMTP_STARTTLS false
else show SMTP_STARTTLS true; show SMTP_SSL false; fi
if [[ -n "$SMTP_USER" ]]; then
  show SMTP_AUTH true; show SMTP_USER "$SMTP_USER"
  set_env SMTP_PASSWORD "$SMTP_PASSWORD"; echo "  SMTP_PASSWORD=(yazıldı)"
else show SMTP_AUTH false; fi
show SMTP_FROM "Hisar <$SMTP_FROM_ADDR>"
show KC_SMTP_FROM "$SMTP_FROM_ADDR"
show ALERT_SMTP_HOST "$SMTP_HOST:$SMTP_PORT"
show ALERT_SMTP_TLS true
show ALERT_EMAIL_FROM "$SMTP_FROM_ADDR"
show ALERT_EMAIL_TO "$ALERT_TO"
if ! grep -qE '^BACKUP_PASSPHRASE=.+' .env; then
  set_env BACKUP_PASSPHRASE "$(openssl rand -hex 32)"
  echo "  BACKUP_PASSPHRASE=(üretildi) — PAROLA YÖNETİCİSİNE KAYDET: grep ^BACKUP_PASSPHRASE= $INFRA/.env"
fi

adim "Üretim denetimi"
python3 env_secrets.py check

adim "Traefik üretim ayarı"
make traefik-config

adim "Çekirdek (Keycloak üretim kipinde)"
make up
echo -n "  Keycloak bekleniyor"
for _ in $(seq 1 60); do
  docker compose ps keycloak --format '{{.Status}}' | grep -q '(healthy)' && break
  echo -n "."; sleep 5
done; echo

adim "Uygulama, izleme, Langfuse"
make up-app
make up-mon
make up-obs

adim "Keycloak adresleri, SMTP; LiteLLM modelleri"
make kc-portal
make kc-smtp
make models-sync

adim "Sunucu güvenlik duvarı (Docker portları)"
make host-firewall

set +e
adim "Kontroller (sunucunun kendisinden; sertifika staging olduğu için -k)"
c() { curl -sk -o /dev/null -w '%{http_code}' --resolve "$1:443:$APP_IP" "https://$1$2"; }
echo "  http → https     : $(curl -s -o /dev/null -w '%{http_code} %{redirect_url}' --resolve "$PORTAL:80:$APP_IP" "http://$PORTAL/")"
echo "  portal           : $(c $PORTAL /)   (200)"
echo "  HSTS             : $(curl -skI --resolve "$PORTAL:443:$APP_IP" "https://$PORTAL/" | grep -i strict-transport | tr -d '\r')"
echo "  API anahtarsız   : $(c $API /v1/models)   (401)"
echo "  giriş sayfası    : $(c $GIRIS /realms/hisar/.well-known/openid-configuration)   (200)"
echo "  Keycloak yönetimi: $(c $GIRIS /admin/)   (403)"
echo "  master realm     : $(c $GIRIS /realms/master/.well-known/openid-configuration)   (403)"
echo "  operatör konsolu : $(c $OPS /)   (200)"
echo "  sertifika        : $(echo | openssl s_client -connect $APP_IP:443 -servername $PORTAL 2>/dev/null | openssl x509 -noout -issuer 2>/dev/null)"

adim "Sağlıksız konteynerler (boşsa hepsi iyi)"
docker compose ps -a --format '{{.Service}} {{.Status}}' | grep -v -E 'healthy\)|Up [0-9]+ (seconds|minutes|hours)$|objectstore-init .*Exited \(0\)'

adim "Sıradaki"
echo "  1) Dışarıdan https://$PORTAL açılıyor mu (staging sertifikası: tarayıcı uyarır, beklenen)."
echo "  2) Doğruysa: docs/16 › Adım 3 — ACME_CA=production."
echo "  3) GPU sunucusunda: docs/16 › Adım 4 (Loki adresi + gpu-firewall)."
