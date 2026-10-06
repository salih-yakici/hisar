#!/bin/bash
# Operatör realm'i (hisar-ops, Y2 / ADR-029). Realm ilk açılışta realm-hisar-ops.json'dan içe aktarılır; bu betik
# idempotenttir.
#   make kc-operator email=<e-posta>   operatör hesabı: platform-operator rolü, geçici parola (bir kez gösterilir),
#                                      ilk girişte parola değişimi + TOTP kurulumu zorunlu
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
    "$K" add-roles "${C[@]}" -r "$R" --uusername "$EMAIL" --rolename platform-operator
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
  *)
    echo "kullanım: ensure-ops.sh operator <e-posta> | cleanup" >&2
    exit 2
    ;;
esac
