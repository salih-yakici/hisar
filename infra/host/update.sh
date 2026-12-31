#!/bin/bash
# Sürüm yükseltme (DP, docs/16 › Sürüm yükseltme). UYGULAMA SUNUCUSUNDA, önce preflight.sh:
#   bash ~/hisar/infra/host/update.sh 2>&1 | tee ~/hisar-guncelle.log            # veri korunur, yalnızca etkilenen
#   bash ~/hisar/infra/host/update.sh --full 2>&1 | tee ~/hisar-guncelle.log     # her şeyi yeniden kur
#   bash ~/hisar/infra/host/update.sh --clean 2>&1 | tee ~/hisar-guncelle.log    # BÜTÜN VERİ SİLİNİR
# Ek bayraklar (ADR-096): --drain (kuyruk boşaltmayı zorla; bakım penceresini de açar), --maintenance (bakım
# penceresini zorla), --resume-drain-state (yarım kalan güncellemenin durum kaydını bilerek kullan).
# Etkilenen kip (host/affected.py): değişen dosyalara göre uygulama / portal / izleme / Langfuse / model ve kısıt
# senkronu. HER güncellemede atlanmaz: .env, yedek, çekirdek (make up), veritabanı göçleri, Keycloak, koruma
# ve kurum realm senkronu (önce kc-provisioner; pencerede eşitleme giriş açılmadan, ikisinin hatası durdurur), LiteLLM ayarı (litellm-settings: elle anahtar değeri kapalı), kasa kurulumu (kök belirteci varsa; kasa değiştiyse servis sırları da, up-app'ten önce),
# şifreli kayıt denetimi, güvenlik duvarı, denetimler. Tanınmayan dosya değiştiyse kendiliğinden tam güncelleme.
# Kasa kimliği dosyaları kasa kurulumundan sonra denetlenir (host/vault.sh env_check; up-app'in check-env'i).
# Kasa yapılandırması (infra/openbao) değiştiyse ve kök belirteci yoksa KOD ÇEKİLMEDEN durur (host/vault.sh).
# Üretim ayarları (alan adları, SMTP, WAF, sertifika) .env'de kalır, yeniden sorulmaz. Sır ekrana basılmaz.
set -euo pipefail
INFRA=$(cd "$(dirname "$0")/.." && pwd)
cd "$INFRA"
source "$INFRA/host/common.sh"
source "$INFRA/host/window.sh"
source "$INFRA/host/vault.sh"
ALL=(--profile app --profile monitoring --profile observability --profile dev --profile build --profile ops)

CLEAN=0
FULL=0
FORCE_DRAIN=0
FORCE_MAINTENANCE=0
RESUME_DRAIN_STATE=0
for arg in "$@"; do
  case "$arg" in
    --clean) CLEAN=1; FULL=1 ;;
    --full) FULL=1 ;;
    --drain) FORCE_DRAIN=1 ;;
    --maintenance) FORCE_MAINTENANCE=1 ;;
    --resume-drain-state) RESUME_DRAIN_STATE=1 ;;
    *) echo "kullanım: update.sh [--full | --clean] [--drain] [--maintenance] [--resume-drain-state]" >&2; exit 2 ;;
  esac
done
# Önceki güncelleme bakım penceresinde / boşaltmada yarım kaldıysa hiçbir şey değişmeden durulur (ADR-096)
drain_state_guard
# Kod çekildikten sonra betik yeni sürümüyle baştan çalışır (common.sh ve bu dosya eski hâliyle kalmasın)
if [[ -z "${GUNCELLE_PREV:-}" ]]; then
  # Gelen aralık kasaya dokunuyorsa ve kök yoksa kod çekilmeden durulur (PREV korunur); UPSTREAM denetlenen commit
  incoming_vault_guard "bash ~/hisar/infra/host/update.sh${*:+ $*}"
  STAMP=$(date +%Y%m%d-%H%M)
  PREV=$(git -C .. rev-parse --short HEAD)

  adim "Başlangıç"
  cp .env ".env.yedek-$STAMP"
  echo "  önceki commit : $PREV"
  echo "  .env yedeği   : $INFRA/.env.yedek-$STAMP"
  echo "  GERİ DÖNÜŞ    : git -C $INFRA/.. checkout $PREV && cp $INFRA/.env.yedek-$STAMP $INFRA/.env"
  echo "                  && make up && make up-app && make up-mon && make up-obs   (veri: docs/08 › Yedekleme)"
  echo "                  Keycloak sürümü değiştiyse make up'tan ÖNCE keycloak veritabanı aşağıdaki Yedek adımının"
  echo "                  yedeğinden döner (yalnız imaj yetmez): docs/08 › Keycloak'ı geri alma"

  adim "Son sürüm"
  if [[ -n "$(git -C .. status --porcelain --untracked-files=no)" ]]; then
    # Sunucuda elle yapılan değişiklik (ör. compose.yml'de bağlanılan adres) birleştirmeyi engeller: silinmez, kenara alınır.
    # Bağlanılan adres artık .env'de (PROXY_BIND); değişiklik gerekirse: git -C ~/hisar stash show -p
    echo "  Yerel değişiklikler kenara alınıyor (git stash, silinmez):"
    git -C .. status --short --untracked-files=no | sed 's/^/    /'
    git -C .. stash push -m "guncelle-$STAMP"
  fi
  git -C .. merge --ff-only "$UPSTREAM"               # denetlenen aralığın aynısı (pull yeniden fetch ederdi)
  git -C .. log --oneline -1
  exec env GUNCELLE_PREV="$PREV" GUNCELLE_STAMP="$STAMP" bash "$INFRA/host/update.sh" "$@"
fi
PREV=$GUNCELLE_PREV
STAMP=$GUNCELLE_STAMP
# Kod çekildikten sonra yarım kalan güncelleme bu komutla sürer: plan yine PREV'e göre çıkar. Yalın ikinci koşuda
# PREV = HEAD olur; pencere açılmaz, uygulama eski imajla kalır (DIS)
FIRST_BACKUP=${GUNCELLE_YEDEK:-}                        # ilk koşunun yedeği: sürdürme koşusunda değişmez
RERUN="${FIRST_BACKUP:+GUNCELLE_YEDEK='$FIRST_BACKUP' }GUNCELLE_PREV=$PREV GUNCELLE_STAMP=$STAMP bash ~/hisar/infra/host/update.sh${*:+ $*}"
trap update_stopped EXIT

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
env_check

adim "Plan"
plan=$(python3 host/affected.py "$PREV" HEAD)        # önce değişkene: eval "$(…)" çıkış kodunu yaymaz
eval "$plan"
if [[ $PLAN_FULL == 1 ]]; then
  echo "  Tanınmayan değişiklik ($PLAN_UNKNOWN): tam güncelleme."
  FULL=1
fi
should_run() { [[ $FULL == 1 || $1 == 1 ]]; }
# Kuyruk boşaltma ve bakım penceresi (ADR-096): işaret dosyaları ya da bayraklar; boşaltma pencereyi de açar,
# temiz kurulumda ikisi de atlanır
window_plan
# Güvenlik ağı (host/vault.sh): 1. aşama kod çekilmeden durur; iki aşama arasında kök dosyası kaybolduysa burada,
# kod çekilmiştir — yeniden koşu komutu PREV'i taşır
require_root_for_vault "$RERUN"
if [[ $FULL == 1 ]]; then
  echo "  Tam güncelleme: bütün servisler yeniden kurulur."
elif [[ "$PREV" == "$(git -C .. rev-parse --short HEAD)" ]]; then
  echo "  Yeni commit yok: yalnızca her güncellemedeki adımlar (yedek, göç, senkron, denetim)."
else
  echo "  Değişikliğe göre: uygulama=$PLAN_APP portal=$PLAN_PORTAL izleme=$PLAN_MONITORING langfuse=$PLAN_LANGFUSE" \
       "modeller=$PLAN_MODELS kısıt-senkronu=$PLAN_LIMITS_SYNC (1 = yapılır)"
fi
echo "  Her güncellemede: .env, yedek, çekirdek, veritabanı göçleri, Keycloak / kurum realm'i / koruma senkronu," \
     "şifreli kayıt denetimi, güvenlik duvarı, denetim. Kasa kurulumu: kök belirteci varsa (kasa=$PLAN_VAULT)."
if [[ $PLAN_MAINTENANCE == 1 ]]; then
  echo "  Bakım penceresi açılacak (kuyruk boşaltma=$PLAN_DRAIN): göçten önce bütün uygulama servisleri durur, dış"
  echo "  giriş kapanır (portal, ops, giriş sayfaları, /v1 API, gömülü sohbet erişilemez; docs/08 › Dağıtım akışı)."
fi

adim "Yedek"
# Yedeğin adı ve o anki Keycloak sürümü: bu adım çekirdekten önce koşar; pencere içindeki yedek göçmüş Keycloak
# verisini taşır, Keycloak'ı geri almaya yaramaz (yarım kalan güncellemenin ikinci koşusundaki de öyle)
KC_BEFORE=$(dc ps keycloak --format '{{.Image}}' 2>/dev/null || true); KC_BEFORE=${KC_BEFORE%@*}
if dc ps postgres --format '{{.Status}}' 2>/dev/null | grep -q healthy && make backup; then
  if [[ -z "$FIRST_BACKUP" ]]; then
    FIRST_BACKUP="$INFRA/$(ls -1d backups/20* | sort | tail -1) (Keycloak: ${KC_BEFORE:-çalışmıyordu})"
    RERUN="GUNCELLE_YEDEK='$FIRST_BACKUP' $RERUN"
  fi
  echo "  GERİ DÖNÜŞ yedeği: $FIRST_BACKUP"
elif [[ $CLEAN == 1 ]]; then
  # Temiz kurulumda veri zaten silinecek (deneme verisi); yedek en iyi çaba — yine de açık onay
  echo "  Yedek alınamadı (yukarıdaki hata). Temiz kurulumda bütün veri silinecek."
  read -r -p "  Yedeksiz devam etmek için büyük harfle YEDEKSIZ yaz: " answer
  [[ "$answer" == "YEDEKSIZ" ]] || { echo "  Vazgeçildi; hiçbir şey silinmedi."; exit 1; }
else
  echo "  Veri korunarak yükseltme yedeksiz yapılmaz; önce yedeği düzelt (make backup)."; exit 1
fi

if [[ $CLEAN == 1 ]]; then
  adim "Temiz kurulum: BÜTÜN VERİ SİLİNECEK (kurumlar, kullanıcılar, belgeler, Keycloak, LiteLLM, izleme)"
  docker volume ls --format '{{.Name}}' | grep -E "^$(basename "$(cd .. && pwd)")_|^hisar_" | sed 's/^/  /' || true
  read -r -p "  Yedek yukarıda. Onaylıyorsan büyük harfle SIL yaz: " answer
  [[ "$answer" == "SIL" ]] || { echo "  Vazgeçildi; hiçbir şey silinmedi."; exit 1; }
  dc "${ALL[@]}" down -v --remove-orphans
  drain_state delete                                  # yarım kalan güncellemenin kaydı da gider (ADR-096)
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
# Keycloak temaları (infra/keycloak/themes) bağlı klasörden okunur ama üretimde (start) açılışta önbelleğe alınır:
# tema değiştiyse Keycloak yeniden başlatılır, yoksa giriş ve kayıt ekranları eski görünümle kalır (ADR-090 ek 2)
if ! git -C .. diff --quiet "$PREV" HEAD -- infra/keycloak/themes; then
  echo "  Keycloak teması değişti: Keycloak yeniden başlatılıyor"
  dc restart keycloak
fi
bekle_keycloak
# Yeni Keycloak'ın istediği yetki eşitlemeden önce. Temiz kurulumda kasadaki imza anahtarı henüz yok: vault_setup sonrası
[[ $CLEAN == 1 ]] || make kc-provisioner

if [[ $PLAN_MAINTENANCE == 1 ]]; then
  # Ön derleme → [kuyruk boşaltma] → durdurma → yedek → göç → kasa → make up-app → [zamanlamalar] (host/window.sh)
  maintenance_window
  # Göç ve kasa bitti: sonraki bir hatada aynı planla koşmak pencereyi yeniden açar, eski imaj etiketini de ezerdi
  RERUN="GUNCELLE_YEDEK='$FIRST_BACKUP' bash ~/hisar/infra/host/update.sh --full"
  trap update_stopped EXIT                            # pencere kendi tuzaklarını kaldırarak çıkar
else
  adim "Veritabanı göçleri"
  [[ $CLEAN == 1 ]] || make db-service-roles
  make migrate
  vault_setup                                         # bao-bootstrap → (kasa değiştiyse) bao-import; up-app'ten önce
  if [[ $CLEAN == 1 ]]; then make kc-provisioner; fi
fi

adim "Uygulama, izleme, Langfuse"
if [[ $PLAN_MAINTENANCE == 1 ]]; then
  echo "  Uygulama servisleri bakım penceresinde yeni kodla açıldı."
elif should_run "$PLAN_APP"; then
  make up-app                                         # bütün uygulama servisleri, sandbox imajı ve kümesi
elif should_run "$PLAN_PORTAL"; then
  dc --profile app up -d --build portal               # yalnızca ön yüz değişti
else
  echo "  Uygulama kodu değişmedi: uygulama servisleri yeniden kurulmadı."
fi
if should_run "$PLAN_MONITORING"; then make up-mon; else echo "  İzleme değişmedi: atlandı."; fi
if should_run "$PLAN_LANGFUSE"; then make up-obs; else echo "  Langfuse değişmedi: atlandı."; fi

adim "Keycloak adresleri, SMTP; LiteLLM modelleri ve koruma kuralları"
make kc-portal
make kc-smtp
if [[ $PLAN_MAINTENANCE == 1 ]]; then
  echo "  Kurum realm'leri bakım penceresinde eşitlendi."
else
  make kc-sync-realms                                 # kurum realm'lerine şablon ve izin kataloğu (değişiklik raporu)
fi
make litellm-settings                                 # AKS: elle anahtar değeri kapalı (güvenlik ayarı; hata yutulmaz)
# Model kataloğu değişince izleme hedefleri de yeniden üretilir (yalnızca açık modeller; ADR-026 eki): kapatılan
# modelin hedefi GPU'da konteyner durmadan kalkar (ServiceDown çalmaz), açılan model izlemeye girer
if should_run "$PLAN_MODELS"; then
  make models-sync
  make gpu-targets
else
  echo "  Model kataloğu değişmedi: models-sync ve gpu-targets atlandı."
fi
# KS: eski kurum koruyucuları (hisar-<kurum>, -sagla) ve politikaları LiteLLM'den silinir; yeniden uygulanabilir
make guardrails-sync || echo "  UYARI: eski kurum koruyucularının temizliği tamamlanamadı (make guardrails-sync yeniden koşulabilir)"
if should_run "$PLAN_LIMITS_SYNC"; then
  echo "  Kurumların takım hızı (team_tpm / team_rpm) LiteLLM'e yazılıyor"
  make limits-sync
fi

adim "Sunucu güvenlik duvarı (Docker portları)"
make host-firewall

adim "Şifreli kayıtlar (eski biçimde kalan var mı)"
# Yalnızca sayar; eski biçim kalmışsa güncelleme durmaz, Sıradaki'de uyarı (çevirme: make crypto-rewrap)
REWRAP_WARNING=""
make crypto-rewrap check=1 || REWRAP_WARNING="Eski biçimde şifreli kayıt var: make crypto-rewrap && make crypto-rewrap check=1"

kontroller

adim "Sandbox denetimleri (kod çalıştırma, web tarayıcısı)"
# GD: imaj, gVisor ve sandbox-service her güncellemede değişebilir; açık olan yetenek kendiliğinden denenir. Geçmezse
# güncelleme durmaz, .env'ye dokunulmaz: kapatmak TL'nin kararı (Sıradaki'deki uyarı)
SANDBOX_WARNINGS=()
run_check() {  # ad, make hedefi, kapatma anahtarı
  local log="/tmp/hisar-$2-$STAMP.log"
  if make "$2" </dev/null >"$log" 2>&1; then
    echo "  $1: tamam ($(grep -c '^tamam' "$log" || true) deneme)"
  else
    echo "  UYARI: $1 denetimi geçmedi; çıktı: $log"
    { grep -E '^SAPMA' "$log" || tail -5 "$log"; } | head -10 | sed 's/^/    /' || true
    SANDBOX_WARNINGS+=("$1 denetimi geçmedi ($log). Kapatmak için .env'de $3=false, sonra make up-app.")
  fi
}
if [[ "$(v SANDBOX_ENABLED)" == false ]]; then
  echo "  Kod çalıştırma kapalı: denetimler atlandı."
elif ! should_run "$PLAN_APP"; then
  echo "  Uygulama ve sandbox değişmedi: denetimler atlandı (zorlamak: update.sh --full)."
else
  run_check "Kod çalıştırma" sandbox-check SANDBOX_ENABLED
  if [[ "$(v BROWSER_ENABLED)" == true ]]; then
    run_check "Web tarayıcısı" sandbox-browser-check BROWSER_ENABLED
  else
    echo "  Web tarayıcısı kapalı: denetim atlandı (açmak: docs/08 › Tarayıcı)."
  fi
fi

adim "Sıradaki"
for u in ${SANDBOX_WARNINGS[@]+"${SANDBOX_WARNINGS[@]}"}; do echo "  UYARI: $u"; done
[[ -z "$REWRAP_WARNING" ]] || echo "  UYARI: $REWRAP_WARNING"
echo "  1) Dışarıdan https://$PORTAL açılıyor mu; girişte https://$GIRIS geliyor mu."
echo "  2) Uygulama sunucusunda: make gpu-check (modeller SAĞLIKLI)."
if [[ $CLEAN == 1 ]]; then
  echo "  3) Temiz kurulum: operatör hesapları yeniden — make kc-operator email=<e-posta> (docs/16 › Adım 5)."
  echo "  4) Sertifika yeniden alındı; ACME_CA=staging ise docs/16 › Adım 3."
fi
echo "  Kod çalıştırma kapalıysa (SANDBOX_ENABLED=false) açmak: gVisor-k3s aşaması (ANAYASA §15.27)."
