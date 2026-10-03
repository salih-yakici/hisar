#!/bin/bash
# Var olan realm'e Grafana girişi (ADR-016): platform-operator rolü + hisar-grafana istemcisi.
# realm-hisar.json yalnızca ilk kurulumda okunur (IGNORE_EXISTING); bu betik idempotenttir.
# Kullanım: make kc-grafana   |   make kc-operator email=<kullanıcı>
set -euo pipefail
: "${KC_GRAFANA_CLIENT_SECRET:?}" "${GRAFANA_ROOT_URL:?}"
K=/opt/keycloak/bin/kcadm.sh
C=(--config /tmp/kcadm.config)
"$K" config credentials "${C[@]}" --server http://localhost:8080 --realm master \
  --user "$KC_BOOTSTRAP_ADMIN_USERNAME" --password "$KC_BOOTSTRAP_ADMIN_PASSWORD" >/dev/null

if [[ "${1:-}" == "operator" ]]; then
  : "${2:?kullanıcı e-postası gerekli}"
  "$K" add-roles "${C[@]}" -r hisar --uusername "$2" --rolename platform-operator
  echo "platform-operator → $2"
  exit 0
fi

"$K" get roles/platform-operator "${C[@]}" -r hisar >/dev/null 2>&1 \
  || "$K" create roles "${C[@]}" -r hisar -s name=platform-operator \
       -s 'description=Hisar platform operatörü: Grafana ve izleme erişimi (ADR-016). Müşteri kullanıcılarına VERİLMEZ.'

CLIENT=$(cat <<JSON
{"clientId": "hisar-grafana", "name": "Hisar Grafana", "enabled": true, "protocol": "openid-connect",
 "publicClient": false, "secret": "$KC_GRAFANA_CLIENT_SECRET",
 "standardFlowEnabled": true, "implicitFlowEnabled": false, "directAccessGrantsEnabled": false,
 "serviceAccountsEnabled": false, "frontchannelLogout": false,
 "redirectUris": ["$GRAFANA_ROOT_URL/login/generic_oauth"], "webOrigins": [],
 "attributes": {"pkce.code.challenge.method": "S256", "post.logout.redirect.uris": "$GRAFANA_ROOT_URL/*"}}
JSON
)
ID=$("$K" get clients "${C[@]}" -r hisar -q clientId=hisar-grafana --fields id --format csv --noquotes)
if [[ -z "$ID" ]]; then
  echo "$CLIENT" | "$K" create clients "${C[@]}" -r hisar -f - >/dev/null
  ID=$("$K" get clients "${C[@]}" -r hisar -q clientId=hisar-grafana --fields id --format csv --noquotes)
else
  echo "$CLIENT" | "$K" update "clients/$ID" "${C[@]}" -r hisar -f -
fi

if ! "$K" get "clients/$ID/protocol-mappers/models" "${C[@]}" -r hisar --fields name --format csv --noquotes | grep -qx "realm roles"; then
  "$K" create "clients/$ID/protocol-mappers/models" "${C[@]}" -r hisar -f - >/dev/null <<'JSON'
{"name": "realm roles", "protocol": "openid-connect", "protocolMapper": "oidc-usermodel-realm-role-mapper",
 "config": {"claim.name": "realm_access.roles", "multivalued": "true", "jsonType.label": "String",
            "id.token.claim": "true", "access.token.claim": "true", "userinfo.token.claim": "true"}}
JSON
fi
echo "hisar-grafana hazır (redirect: $GRAFANA_ROOT_URL/login/generic_oauth)"
