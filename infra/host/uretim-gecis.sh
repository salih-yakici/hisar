#!/bin/bash
# Uygulama sunucusunu üretime geçir (ADR-035, docs/16). UYGULAMA SUNUCUSUNDA, depo kökünden bağımsız çalışır:
#   bash ~/hisar/infra/host/uretim-gecis.sh
# Bilinen değerler aşağıda; bilinmeyenler (ACME e-postası, WAF IP'leri, SMTP) sorulur. Parolalar ekrana yazılmaz.
# Sertifika önce Let's Encrypt STAGING'den alınır (tarayıcı güvenmez); doğrulanınca docs/16 › Adım 3.
set -euo pipefail
INFRA=$(cd "$(dirname "$0")/.." && pwd)
cd "$INFRA"

source "$INFRA/host/ortak.sh"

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
bekle_keycloak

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

kontroller

adim "Sıradaki"
echo "  1) Dışarıdan https://$PORTAL açılıyor mu (staging sertifikası: tarayıcı uyarır, beklenen)."
echo "  2) Doğruysa: docs/16 › Adım 3 — ACME_CA=production."
echo "  3) GPU sunucusunda: docs/16 › Adım 4 (Loki adresi + gpu-firewall)."
