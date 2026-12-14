#!/bin/bash
# Uygulama sunucusunu üretime geçir (ADR-035, docs/16). UYGULAMA SUNUCUSUNDA, depo kökünden bağımsız çalışır:
#   bash ~/hisar/infra/host/production-cutover.sh
# Bilinen değerler aşağıda; bilinmeyenler (ACME e-postası, WAF IP'leri, SMTP) sorulur. Parolalar ekrana yazılmaz.
# Sertifika önce Let's Encrypt STAGING'den alınır (tarayıcı güvenmez); doğrulanınca docs/16 › Adım 3.
set -euo pipefail
INFRA=$(cd "$(dirname "$0")/.." && pwd)
cd "$INFRA"

source "$INFRA/host/common.sh"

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
uretim_ayarlari
show ACME_EMAIL "$ACME_EMAIL"
show ACME_CA staging
show TRUSTED_PROXY_IPS "$TRUSTED_PROXY_IPS"
show TRUSTED_PROXY_MODE "$TRUSTED_PROXY_MODE"
smtp_ayarla "$SMTP_HOST" "$SMTP_PORT" "$SMTP_USER" "$SMTP_PASSWORD" "$SMTP_FROM_ADDR" "$ALERT_TO"
yedek_parolasi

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
make litellm-settings      # AKS: elle anahtar değeri kapalı
make models-sync

adim "Sunucu güvenlik duvarı (Docker portları)"
make host-firewall

kontroller

adim "Sıradaki"
echo "  1) Dışarıdan https://$PORTAL açılıyor mu (staging sertifikası: tarayıcı uyarır, beklenen)."
echo "  2) Doğruysa: docs/16 › Adım 3 — ACME_CA=production."
echo "  3) GPU sunucusunda: docs/16 › Adım 4 (Loki adresi + gpu-firewall)."
