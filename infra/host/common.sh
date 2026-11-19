# shellcheck shell=bash
# Sunucu betiklerinin ortak parçaları (production-cutover.sh, update.sh, preflight.sh): `source` edilir, $INFRA'da.
# Değerler ekrana yalnızca `show` ile ve yalnızca gizli olmayanlar için yazılır.
APP_IP=172.16.225.10
GPU_IP=172.16.225.20
DOMAIN=bulutpark.cloud   # FQDN (ağ ekibi, 2026-10-19); e-posta alanı ayrı: bulutpark.com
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

SMTP_DEFAULT_HOST=bulutpark-cloud.mail.protection.outlook.com   # kurum Microsoft 365 (DP; kimlik doğrulamasız, STARTTLS)
SMTP_DEFAULT_PORT=25

uretim_ayarlari() {  # sabit üretim ayarları (ADR-035); yeniden uygulanabilir, sır içermez
  show HISAR_ENV prod
  show COMPOSE_PROFILES ""
  # 0.0.0.0 (TL, 2026-10-16): WAF/NAT trafiği 172.16.225.10 dışında bir hedef adresle teslim ediyor; belirli IP'ye
  # bağlanınca Docker o paketleri iletmiyor. Süzme host-firewall'da (dış arayüz, TRUSTED_PROXY_IPS).
  show PROXY_BIND 0.0.0.0
  show PROXY_PORT 80
  show PROXY_TLS_PORT 443
  show PORTAL_HOST $PORTAL;  show PORTAL_ORIGIN https://$PORTAL
  show API_HOST $API;        show API_ORIGIN https://$API
  show OPS_HOST $OPS;        show OPS_ORIGIN https://$OPS
  show KC_HOST $GIRIS;       show KC_HOSTNAME https://$GIRIS
  show KC_COMMAND start
  show TRAEFIK_STATIC traefik.prod.yml
  # GEÇİCİ kip (WAF arka uç SSL'i kapalı, WAF_BACKEND_TLS=false) korunur; WAF SSL'i açınca o satır silinir
  if [[ "$(python3 env_secrets.py value WAF_BACKEND_TLS)" == "false" ]]; then
    show TRAEFIK_ENTRYPOINT wafhttp; show PROXY_TLS_TARGET 8081
  else
    show TRAEFIK_ENTRYPOINT websecure; show PROXY_TLS_TARGET 8443
  fi
  show SESSION_COOKIE_SECURE true
  show GRAFANA_COOKIE_SECURE true
  show OPS_ALLOWED_IPS "0.0.0.0/0,::/0"
  show LOKI_BIND $APP_IP
  show GPU_HOST_IP $GPU_IP
  show RERANKER litellm      # aramada yeniden sıralama, GPU'daki reranker (RR; check-env ister)
  for k in MCP_DEV_HOSTS SSO_DEV_HOSTS SSO_DEV_DOMAINS; do show $k ""; done
}

smtp_ayarla() {  # host port kullanıcı parola gönderen alarm-alıcısı — portal, Keycloak ve alarmlar aynı sunucudan; TLS zorunlu
  local host=$1 port=$2 user=$3 pass=$4 from=$5 alert_to=$6
  show SMTP_HOST "$host";  show SMTP_PORT "$port"
  show KC_SMTP_HOST "$host"; show KC_SMTP_PORT "$port"
  if [[ "$port" == 465 ]]; then show SMTP_SSL true; show SMTP_STARTTLS false
  else show SMTP_STARTTLS true; show SMTP_SSL false; fi
  if [[ -n "$user" ]]; then
    show SMTP_AUTH true; show SMTP_USER "$user"
    set_env SMTP_PASSWORD "$pass"; echo "  SMTP_PASSWORD=(yazıldı)"
  else show SMTP_AUTH false; fi
  show SMTP_FROM "Hisar <$from>"
  show KC_SMTP_FROM "$from"
  show ALERT_SMTP_HOST "$host:$port"
  show ALERT_SMTP_TLS true
  show ALERT_EMAIL_FROM "$from"
  show ALERT_EMAIL_TO "$alert_to"
}

yedek_parolasi() {  # yedekler onsuz açılmaz: yoksa üretilir, değeri basılmaz
  if ! grep -qE '^BACKUP_PASSPHRASE=.+' .env; then
    set_env BACKUP_PASSPHRASE "$(openssl rand -hex 32)"
    echo "  BACKUP_PASSPHRASE=(üretildi) — PAROLA YÖNETİCİSİNE KAYDET: grep ^BACKUP_PASSPHRASE= $INFRA/.env"
  fi
}

dc() { docker compose --env-file .env -f compose.yml "$@"; }

bekle_keycloak() {  # üretim kipinde Keycloak'ın açılışı birkaç dakika sürebilir
  echo -n "  Keycloak bekleniyor"
  for _ in $(seq 1 60); do
    dc ps keycloak --format '{{.Status}}' | grep -q '(healthy)' && break
    echo -n "."; sleep 5
  done; echo
}

kontroller() {  # sunucunun kendisinden; staging sertifikasında da çalışsın diye -k
  set +e
  adim "Kontroller"
  c() { curl -sk -o /dev/null -w '%{http_code}' --resolve "$1:443:$APP_IP" "https://$1$2"; }
  echo "  http → https     : $(curl -s -o /dev/null -w '%{http_code} %{redirect_url}' --resolve "$PORTAL:80:$APP_IP" "http://$PORTAL/")"
  echo "  portal           : $(c $PORTAL /)   (200)"
  echo "  HSTS             : $(curl -skI --resolve "$PORTAL:443:$APP_IP" "https://$PORTAL/" | grep -i strict-transport | tr -d '\r')"
  echo "  API anahtarsız   : $(c $API /v1/models)   (401)"
  echo "  giriş sayfası    : $(c $GIRIS /realms/hisar/.well-known/openid-configuration)   (200)"
  local kurum; kurum=$(dc exec -T postgres sh -c 'psql -U "$POSTGRES_USER" -d hisar -tAc "SELECT slug FROM tenants WHERE status = '"'"'active'"'"' ORDER BY created_at LIMIT 1"' 2>/dev/null | tr -d '\r')
  [[ -n "$kurum" ]] && echo "  kurum realm'i    : $(c $GIRIS /realms/t-$kurum/.well-known/openid-configuration)   (200; t-$kurum)"
  echo "  Keycloak yönetimi: $(c $GIRIS /admin/)   (403)"
  echo "  master realm     : $(c $GIRIS /realms/master/.well-known/openid-configuration)   (403)"
  echo "  operatör konsolu : $(c $OPS /)   (200)"
  echo "  sertifika        : $(echo | openssl s_client -connect $APP_IP:443 -servername $PORTAL 2>/dev/null | openssl x509 -noout -issuer 2>/dev/null)"
  adim "Sağlıksız konteynerler (boşsa hepsi iyi)"
  dc --profile app --profile monitoring --profile observability ps -a --format '{{.Service}} {{.Status}}' \
    | grep -v -E '\(healthy\)$|Up ([0-9]+ [a-z]+|About an? [a-z]+|Less than a second)$|Exited \(0\)'
  set -e
}
