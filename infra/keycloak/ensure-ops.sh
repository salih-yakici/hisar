#!/bin/bash
# Operatör realm'i (hisar-ops, Y2 / ADR-029). Realm ilk açılışta realm-hisar-ops.json'dan içe aktarılır; bu betik
# idempotenttir.
#   make kc-operator email=<e-posta> [rol=catalog-editor]
#                                      operatör hesabı: platform-operator (varsayılan) ya da catalog-editor rolü
#                                      (yalnızca şablon kataloğu, SK), geçici parola (bir kez gösterilir), ilk
#                                      girişte parola değişimi + TOTP kurulumu zorunlu
#   make kc-ops-cleanup                müşteri realm'inden (hisar) eski platform-operator rolü ve hisar-grafana
#                                      istemcisi kaldırılır: operatör yetkisi müşteri realm'inde atanamaz
set -euo pipefail
K=/opt/keycloak/bin/kcadm.sh
C=(--config /tmp/kcadm.config)
"$K" config credentials "${C[@]}" --server http://localhost:8080 --realm master \
  --user "$KC_BOOTSTRAP_ADMIN_USERNAME" --password "$KC_BOOTSTRAP_ADMIN_PASSWORD" >/dev/null
R=hisar-ops

case "${1:-}" in
  operator)
    EMAIL="${2:?kullanıcı e-postası gerekli}"
    ROLE="${3:-platform-operator}"
    case "$ROLE" in platform-operator|catalog-editor) ;; *) echo "rol: platform-operator | catalog-editor" >&2; exit 2;; esac
    # Realm içe aktarması var olan realm'i okumaz (IGNORE_EXISTING): katalog editörü rolü sonradan eklendi
    "$K" get "roles/$ROLE" "${C[@]}" -r "$R" >/dev/null 2>&1 \
      || "$K" create roles "${C[@]}" -r "$R" -s "name=$ROLE" \
           -s "description=Katalog editörü: operatör konsolunda yalnızca şablon kataloğu (SK, ADR-080)" >/dev/null
    ID=$("$K" get users "${C[@]}" -r "$R" -q "email=$EMAIL" -q exact=true --fields id --format csv --noquotes)
    if [[ -z "$ID" ]]; then
      "$K" create users "${C[@]}" -r "$R" -s "username=$EMAIL" -s "email=$EMAIL" -s emailVerified=true \
        -s enabled=true -s 'requiredActions=["UPDATE_PASSWORD","CONFIGURE_TOTP"]' >/dev/null
      TEMP=$(head -c 18 /dev/urandom | base64 | tr -d '/+=' | head -c 20)
      "$K" set-password "${C[@]}" -r "$R" --username "$EMAIL" --new-password "$TEMP" --temporary
      echo "operatör oluşturuldu: $EMAIL"
      echo "geçici parola (bir kez gösterilir, güvenli kanaldan ilet): $TEMP"
    else
      echo "operatör zaten var: $EMAIL"
    fi
    "$K" add-roles "${C[@]}" -r "$R" --uusername "$EMAIL" --rolename "$ROLE"
    echo "rol: $ROLE (oturumdaysa yeniden giriş gerekir)"
    ;;
  cleanup)
    for U in $("$K" get roles/platform-operator/users "${C[@]}" -r hisar --fields username --format csv --noquotes 2>/dev/null); do
      "$K" remove-roles "${C[@]}" -r hisar --uusername "$U" --rolename platform-operator
      echo "hisar realm'i: platform-operator rolü kaldırıldı → $U (hisar-ops'ta yeniden oluştur: make kc-operator)"
    done
    "$K" delete roles/platform-operator "${C[@]}" -r hisar 2>/dev/null && echo "hisar realm'i: platform-operator rolü silindi" || true
    ID=$("$K" get clients "${C[@]}" -r hisar -q clientId=hisar-grafana --fields id --format csv --noquotes)
    if [[ -n "$ID" ]]; then "$K" delete "clients/$ID" "${C[@]}" -r hisar && echo "hisar realm'i: hisar-grafana istemcisi silindi"; fi
    echo "tamam: operatör kimliği yalnızca hisar-ops realm'inde"
    ;;
  smtp)
    # 1. tur Ö10: iki realm'in SMTP ayarı .env'den (içe aktarma yalnızca ilk kurulumda okur; değişince bu komut)
    # Gönderen adı: müşteri realm'i kamuya açık adla (Fabreon, ADR-090 eki), operatör realm'i Hisar
    for REALM in hisar hisar-ops; do
      FROM_NAME=Hisar; [[ "$REALM" == hisar ]] && FROM_NAME=Fabreon
      "$K" update "realms/$REALM" "${C[@]}" \
        -s "smtpServer.host=${KC_SMTP_HOST}" -s "smtpServer.port=${KC_SMTP_PORT}" \
        -s "smtpServer.from=${KC_SMTP_FROM:-noreply@hisar.local}" -s "smtpServer.fromDisplayName=$FROM_NAME" \
        -s "smtpServer.starttls=${KC_SMTP_STARTTLS:-false}" -s "smtpServer.ssl=${KC_SMTP_SSL:-false}" \
        -s "smtpServer.auth=${KC_SMTP_AUTH:-false}" -s "smtpServer.user=${KC_SMTP_USER:-}" \
        -s "smtpServer.password=${KC_SMTP_PASSWORD:-}"
      echo "$REALM: SMTP ${KC_SMTP_HOST}:${KC_SMTP_PORT} starttls=${KC_SMTP_STARTTLS:-false} ssl=${KC_SMTP_SSL:-false} auth=${KC_SMTP_AUTH:-false}"
    done
    ;;
  password-policy)
    # 1. tur Ö11: yaygın parola kara listesi (password-blacklists/hisar-yaygin.txt) her iki realm'de
    "$K" update realms/hisar "${C[@]}" -s 'passwordPolicy=length(12) and notUsername and notEmail and passwordBlacklist(hisar-yaygin.txt)'
    "$K" update realms/hisar-ops "${C[@]}" -s 'passwordPolicy=length(14) and notUsername and notEmail and passwordBlacklist(hisar-yaygin.txt)'
    echo "parola politikası: hisar 12+, hisar-ops 14+, kara liste hisar-yaygin.txt"
    ;;
  *)
    echo "kullanım: ensure-ops.sh operator <e-posta> [platform-operator|catalog-editor] | cleanup | smtp | password-policy" >&2
    exit 2
    ;;
esac
