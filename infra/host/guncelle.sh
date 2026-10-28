#!/bin/bash
# Sürüm yükseltme (DP, docs/16 › Sürüm yükseltme). UYGULAMA SUNUCUSUNDA, önce on-kontrol.sh:
#   bash ~/hisar/infra/host/guncelle.sh 2>&1 | tee ~/hisar-guncelle.log            # veri korunur
#   bash ~/hisar/infra/host/guncelle.sh --temiz 2>&1 | tee ~/hisar-guncelle.log    # BÜTÜN VERİ SİLİNİR
# Üretim ayarları (alan adları, SMTP, WAF, sertifika) .env'de kalır, yeniden sorulmaz. Sır ekrana basılmaz.
set -euo pipefail
INFRA=$(cd "$(dirname "$0")/.." && pwd)
cd "$INFRA"
source "$INFRA/host/ortak.sh"
ALL=(--profile app --profile monitoring --profile observability --profile dev --profile build --profile ops)

TEMIZ=0
case "${1:-}" in
  --temiz) TEMIZ=1 ;;
  "") ;;
  *) echo "kullanım: guncelle.sh [--temiz]" >&2; exit 2 ;;
esac
# Kod çekildikten sonra betik yeni sürümüyle baştan çalışır (ortak.sh ve bu dosya eski hâliyle kalmasın)
if [[ -z "${GUNCELLE_PREV:-}" ]]; then
  STAMP=$(date +%Y%m%d-%H%M)
  PREV=$(git -C .. rev-parse --short HEAD)

  adim "Başlangıç"
  cp .env ".env.yedek-$STAMP"
  echo "  önceki commit : $PREV"
  echo "  .env yedeği   : $INFRA/.env.yedek-$STAMP"
  echo "  GERİ DÖNÜŞ    : git -C $INFRA/.. checkout $PREV && cp $INFRA/.env.yedek-$STAMP $INFRA/.env"
  echo "                  && make up && make up-app && make up-mon && make up-obs   (veri: docs/08 › Yedekleme)"

  adim "Son sürüm"
  if [[ -n "$(git -C .. status --porcelain --untracked-files=no)" ]]; then
    # Sunucuda elle yapılan değişiklik (ör. compose.yml'de bağlanılan adres) pull'u engeller: silinmez, kenara alınır.
    # Bağlanılan adres artık .env'de (PROXY_BIND); değişiklik gerekirse: git -C ~/hisar stash show -p
    echo "  Yerel değişiklikler kenara alınıyor (git stash, silinmez):"
    git -C .. status --short --untracked-files=no | sed 's/^/    /'
    git -C .. stash push -m "guncelle-$STAMP"
  fi
  git -C .. pull --ff-only
  git -C .. log --oneline -1
  exec env GUNCELLE_PREV="$PREV" GUNCELLE_STAMP="$STAMP" bash "$INFRA/host/guncelle.sh" "$@"
fi
PREV=$GUNCELLE_PREV
STAMP=$GUNCELLE_STAMP

adim ".env: yeni sırlar ve ayarlar"
python3 env_secrets.py sync
uretim_ayarlari
v() { python3 env_secrets.py value "$1"; }
if [[ -z "$(v ACME_EMAIL)" ]]; then
  ask ACME_EMAIL "Let's Encrypt e-postası (sertifika uyarıları)"; show ACME_EMAIL "$ACME_EMAIL"; show ACME_CA staging
fi
if [[ -z "$(v TRUSTED_PROXY_MODE)" ]]; then
  # Boş IP listesi: 80/443 herkese açık kalır, istemci IP'si WAF'ınki görünür (hız sınırı, denetim) — sonra eklenebilir
  ask TRUSTED_PROXY_IPS "WAF / yük dengeleyicinin iç IP'leri (virgülle; bilinmiyorsa boş)"
  ask TRUSTED_PROXY_MODE "WAF modu: headers (TLS'i WAF açar) | proxy (L4 geçiş)" headers
  show TRUSTED_PROXY_IPS "$TRUSTED_PROXY_IPS"; show TRUSTED_PROXY_MODE "$TRUSTED_PROXY_MODE"
fi
if [[ "$(v SMTP_HOST)" =~ ^(|localhost|mailpit)$ ]]; then
  # Mailpit yalnızca yerelde: kurum SMTP'si (Microsoft 365, port 25, STARTTLS, kimlik doğrulamasız)
  ask SMTP_HOST "SMTP sunucusu" "$SMTP_DEFAULT_HOST"
  ask SMTP_PORT "SMTP portu (25/587 STARTTLS, 465 SSL)" "$SMTP_DEFAULT_PORT"
  ask SMTP_USER "SMTP kullanıcısı (kimlik doğrulama yoksa boş)"
  SMTP_PASSWORD=""; [[ -n "$SMTP_USER" ]] && ask_secret SMTP_PASSWORD "SMTP parolası"
  ask SMTP_FROM_ADDR "Gönderen adresi (Microsoft 365'te kabul edilen alan)" "noreply@$DOMAIN"
  ask ALERT_TO "Alarm e-postalarının gideceği adres"
  smtp_ayarla "$SMTP_HOST" "$SMTP_PORT" "$SMTP_USER" "$SMTP_PASSWORD" "$SMTP_FROM_ADDR" "$ALERT_TO"
fi
if [[ "$(v ALERT_EMAIL_TO)" =~ ^(|.*\.local)$ ]]; then
  # SMTP'den ayrı: SMTP dolu olsa da alarm adresi yerel kurulumdan kalmış olabilir
  ask ALERT_TO "Alarm e-postalarının gideceği adres (tek satır)"
  show ALERT_EMAIL_TO "$ALERT_TO"
fi
yedek_parolasi
if [[ -z "$(v SANDBOX_ENABLED)" ]]; then
  # DP K1 b: sunucuda gVisor k3s'e kaydedilip sandbox-check temiz çıkana kadar kod çalıştırma kapalı (§15.27)
  show SANDBOX_ENABLED false
fi
python3 env_secrets.py check

adim "Yedek"
if dc ps postgres --format '{{.Status}}' 2>/dev/null | grep -q healthy && make backup; then
  :
elif [[ $TEMIZ == 1 ]]; then
  # Temiz kurulumda veri zaten silinecek (deneme verisi); yedek en iyi çaba — yine de açık onay
  echo "  Yedek alınamadı (yukarıdaki hata). Temiz kurulumda bütün veri silinecek."
  read -r -p "  Yedeksiz devam etmek için büyük harfle YEDEKSIZ yaz: " onay
  [[ "$onay" == "YEDEKSIZ" ]] || { echo "  Vazgeçildi; hiçbir şey silinmedi."; exit 1; }
else
  echo "  Veri korunarak yükseltme yedeksiz yapılmaz; önce yedeği düzelt (make backup)."; exit 1
fi

if [[ $TEMIZ == 1 ]]; then
  adim "Temiz kurulum: BÜTÜN VERİ SİLİNECEK (kurumlar, kullanıcılar, belgeler, Keycloak, LiteLLM, izleme)"
  docker volume ls --format '{{.Name}}' | grep -E "^$(basename "$(cd .. && pwd)")_|^hisar_" | sed 's/^/  /' || true
  read -r -p "  Yedek yukarıda. Onaylıyorsan büyük harfle SIL yaz: " onay
  [[ "$onay" == "SIL" ]] || { echo "  Vazgeçildi; hiçbir şey silinmedi."; exit 1; }
  dc "${ALL[@]}" down -v --remove-orphans
fi

adim "Traefik üretim ayarı"
make traefik-config

adim "Çekirdek"
make up
# Geçidin yapılandırması ve koruyucu dosyası (infra/litellm) açılışta okunur; bağlama değişmediği için compose
# konteyneri yeniden kurmaz — değiştiyse yeniden başlatılır (AK)
if ! git -C .. diff --quiet "$PREV" HEAD -- infra/litellm infra/models.toml; then
  echo "  Model geçidi yapılandırması değişti: LiteLLM yeniden başlatılıyor"
  dc restart litellm
fi
bekle_keycloak

adim "Veritabanı göçleri"
[[ $TEMIZ == 1 ]] || make db-service-roles
make migrate

adim "Uygulama, izleme, Langfuse"
make up-app
make up-mon
make up-obs

adim "Keycloak adresleri, SMTP; LiteLLM modelleri ve koruma kuralları"
make kc-portal
make kc-smtp
make models-sync
make guardrails-sync || echo "  UYARI: koruma uzlaştırması tamamlanamadı (GuardrailsNotLoaded alarmına bak)"

adim "Sunucu güvenlik duvarı (Docker portları)"
make host-firewall

kontroller

adim "Sandbox denetimleri (kod çalıştırma, web tarayıcısı)"
# GD: imaj, gVisor ve sandbox-service her güncellemede değişebilir; açık olan yetenek kendiliğinden denenir. Geçmezse
# güncelleme durmaz, .env'ye dokunulmaz: kapatmak TL'nin kararı (Sıradaki'deki uyarı)
SANDBOX_UYARI=()
denetle() {  # ad, make hedefi, kapatma anahtarı
  local log="/tmp/hisar-$2-$STAMP.log"
  if make "$2" </dev/null >"$log" 2>&1; then
    echo "  $1: tamam ($(grep -c '^tamam' "$log" || true) deneme)"
  else
    echo "  UYARI: $1 denetimi geçmedi; çıktı: $log"
    { grep -E '^SAPMA' "$log" || tail -5 "$log"; } | head -10 | sed 's/^/    /' || true
    SANDBOX_UYARI+=("$1 denetimi geçmedi ($log). Kapatmak için .env'de $3=false, sonra make up-app.")
  fi
}
if [[ "$(v SANDBOX_ENABLED)" == false ]]; then
  echo "  Kod çalıştırma kapalı: denetimler atlandı."
else
  denetle "Kod çalıştırma" sandbox-check SANDBOX_ENABLED
  if [[ "$(v BROWSER_ENABLED)" == true ]]; then
    denetle "Web tarayıcısı" sandbox-browser-check BROWSER_ENABLED
  else
    echo "  Web tarayıcısı kapalı: denetim atlandı (açmak: docs/08 › Tarayıcı)."
  fi
fi

adim "Sıradaki"
for u in ${SANDBOX_UYARI[@]+"${SANDBOX_UYARI[@]}"}; do echo "  UYARI: $u"; done
echo "  1) Dışarıdan https://$PORTAL açılıyor mu; girişte https://$GIRIS geliyor mu."
echo "  2) Uygulama sunucusunda: make gpu-check (modeller SAĞLIKLI)."
if [[ $TEMIZ == 1 ]]; then
  echo "  3) Temiz kurulum: operatör hesapları yeniden — make kc-operator email=<e-posta> (docs/16 › Adım 5)."
  echo "  4) Sertifika yeniden alındı; ACME_CA=staging ise docs/16 › Adım 3."
fi
echo "  Kod çalıştırma kapalıysa (SANDBOX_ENABLED=false) açmak: gVisor-k3s aşaması (ANAYASA §15.27)."
