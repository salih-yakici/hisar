# shellcheck shell=bash
# Kasa adımları (SG F1, ADR-091; docs/16 › Kasa yapılandırması değişince). update.sh `source` eder; $INFRA'da,
# common.sh'tan sonra; window.sh de vault_setup'ı kullanır. Testler (backend/tests/test_update_plan.py) gerçek git
# kurgusunda ve sahte make ile çağırır.
#
# Kasa yapılandırması (infra/openbao/) değiştiyse kasa kurulumu kök belirteci ister; sunucuda kök iptal edilmiş ve
# kurulum dosyası çevrimdışındadır. Kök yoksa güncelleme KOD ÇEKİLMEDEN durur (incoming_vault_guard; 2. aşamadaki
# require_root_for_vault güvenlik ağıdır). Kökle: göç → bao-bootstrap → (kasa değiştiyse) bao-import → make up-app.
# Plan çıktısı önce değişkene atanır, sonra eval edilir: `eval "$(…)"` iç komutun çıkış kodunu yaymaz. Bu işlevler
# yalın komut olarak çağrılır (if / || / && / ! bağlamında bash errexit'i kapatır).
# Kimlik dosyaları (secrets/approle/*.json) kasa kurulumundan sonra denetlenir (GH): kök varsa Plan'dan önce env_check
# kimlik dışı denetler, eksik kimliği vault_setup yazar ve make up-app'in check-env'i tamamını denetler.

has_root_token() {  # kasa kurulum dosyasında kök belirteci var mı (değer okunmaz, basılmaz)
  [[ -f secrets/openbao-init.json ]] && python3 -c 'import json,sys; sys.exit(0 if json.load(open("secrets/openbao-init.json")).get("root_token") else 1)'
}

require_root_for_vault() {  # <yeniden-koşu komutu> [<ön ek>]: PLAN_VAULT=1 ve kök yoksa hiçbir şey değişmeden dur
  # PLAN_VAULT varsayılansız okunur: plan bir yoldan boş kaldıysa set -u durdurur, "kasa değişmedi" sayılmaz
  if [[ $PLAN_VAULT == 1 ]] && ! has_root_token; then
    echo "  ${2:+$2 }Kasa yapılandırması değişti (infra/openbao): kasa kurulumu kök belirteci ister. Hiçbir servis değişmedi."
    echo "  1) Kurulum dosyasının çevrimdışı kopyasını infra/secrets/openbao-init.json olarak koy (chmod 600)"
    echo "  2) make bao-root          (kurtarma anahtarlarıyla yeni kök belirteci)"
    echo "  3) $1"
    echo "  4) make bao-root-revoke && shred -u secrets/openbao-init.json"
    exit 1
  fi
}

incoming_vault_guard() {  # <yeniden-koşu komutu>: kod çekilmeden, gelen aralığın planı; UPSTREAM'i atar
  local incoming
  git -C .. fetch
  UPSTREAM=$(git -C .. rev-parse '@{u}')                       # upstream yoksa atama çıkış kodunu yayar → durur
  # Sınıflandırma gelen sürümün affected.py'sinden (2. aşamanın vereceği kararla aynı); dosya yoksa ya da hata
  # verirse atama pipefail ile sıfırdan farklı döner, set -e çekmeden önce durdurur
  incoming=$(git -C .. show "$UPSTREAM:infra/host/affected.py" | python3 - HEAD "$UPSTREAM")
  eval "$incoming"
  require_root_for_vault "$1" "Kod çekilmedi."
}

env_check() {  # Plan'dan önce: kök varsa kimlik dosyalarını kasa kurulumu yazar (vault_setup, make up-app'ten önce;
               # up-app'in check-env'i tam denetler); kök yoksa yazılmayacak, eksik kimlik şimdi durdurur (hiçbir şey
               # değişmeden)
  if has_root_token; then
    python3 env_secrets.py check-core
  else
    python3 env_secrets.py check
  fi
}

vault_setup() {  # göçten sonra, make up-app'ten önce (pencere içi ve dışı aynı sıra)
  adim "Kasa kurulumu (politikalar, servis kimlikleri, anahtarlar)"
  if has_root_token; then
    make bao-bootstrap                                # yeniden uygulanabilir; değişmeyene dokunmaz
  else
    echo "  Kök belirteci yok (iptal edilmiş): atlandı. Kasa yapılandırması değişmedi."
  fi
  # Yeni okuyucu servis ve yeni alan up-app'te sırrı bulmalı: servis KV'leri şablondan baştan yazılır (ADR-091 sırası)
  if [[ $PLAN_VAULT == 1 ]]; then
    adim "Kasa: servis sırları (bao-import)"
    make bao-import
  fi
}
