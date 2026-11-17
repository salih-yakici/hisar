#!/bin/bash
# Kurum realm'lerini açan kimlik (YT1, ADR-092): master realm'de `hisar-provisioner` servis hesabı, yalnızca
# `create-realm` rolü. Keycloak realm'i açan hesabı o realm'in yöneticisi yapar; bu kimlik yalnızca kendi açtığı
# kurum realm'lerini yönetir (hisar, hisar-ops, master 403). İstemci kimliği kasada imzalı JWT (private_key_jwt):
# açık anahtar (JWKS) stdin'den gelir, sır yok. Yeniden uygulanabilir.
#   make kc-provisioner
set -euo pipefail
K=/opt/keycloak/bin/kcadm.sh
C=(--config /tmp/kcadm.config)
JWKS=$(cat)
[[ "$JWKS" == *'"keys"'* ]] || { echo "JWKS stdin'den gelmedi" >&2; exit 2; }
"$K" config credentials "${C[@]}" --server http://localhost:8080 --realm master \
  --user "$KC_BOOTSTRAP_ADMIN_USERNAME" --password "$KC_BOOTSTRAP_ADMIN_PASSWORD" >/dev/null
ID=$("$K" get clients "${C[@]}" -r master -q clientId=hisar-provisioner --fields id --format csv --noquotes)
if [[ -z "$ID" ]]; then
  "$K" create clients "${C[@]}" -r master -s clientId=hisar-provisioner -s enabled=true -s publicClient=false \
    -s serviceAccountsEnabled=true -s standardFlowEnabled=false -s directAccessGrantsEnabled=false \
    -s clientAuthenticatorType=client-jwt >/dev/null
  ID=$("$K" get clients "${C[@]}" -r master -q clientId=hisar-provisioner --fields id --format csv --noquotes)
fi
# Gövde dosya olarak (-f -): -s değeri yeniden ayrıştırır ve JWKS dizgisini bozar (ölçüldü)
ESC=$(printf '%s' "$JWKS" | sed 's/\\/\\\\/g; s/"/\\"/g')
# Hafif erişim belirteci: realm başına yönetici rolleri belirtece girmez, Keycloak yetkiyi sunucuda bakar. Yoksa her
# açılan realm belirteci büyütür; ~130 realm'de üstbilgi sınırı aşılır (HTTP 431, ölçüldü).
printf '{"clientAuthenticatorType":"client-jwt","attributes":{"use.jwks.string":"true","jwks.string":"%s","token.endpoint.auth.signing.alg":"RS256","client.use.lightweight.access.token.enabled":"true"}}' "$ESC" \
  | "$K" update "clients/$ID" "${C[@]}" -r master -f -
SA=$("$K" get "clients/$ID/service-account-user" "${C[@]}" -r master --fields username --format csv --noquotes)
"$K" add-roles "${C[@]}" -r master --uusername "$SA" --rolename create-realm >/dev/null
echo "hisar-provisioner: create-realm, private_key_jwt (kasadaki ops-provisioner anahtarı)"
