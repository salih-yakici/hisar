#!/bin/bash
# Var olan realm'de hisar-portal istemcisini konteyner çalışma biçimine hazırlar (docs/04 › İki
# çalışma biçimi). Geliştirme adresleri (localhost:8100, :5173) korunur, konteyner adresleri eklenir.
# Arka kanal çıkışı tek adres kabul eder → portal-api (iç ağ; proxy'de dışarı kapalı, Y6).
set -euo pipefail
: "${KC_PORTAL_CONTAINER_URL:?}"   # ör. http://portal.localhost:8088
K=/opt/keycloak/bin/kcadm.sh
C=(--config /tmp/kcadm.config)
"$K" config credentials "${C[@]}" --server http://localhost:8080 --realm master \
  --user "$KC_BOOTSTRAP_ADMIN_USERNAME" --password "$KC_BOOTSTRAP_ADMIN_PASSWORD" >/dev/null

ID=$("$K" get clients "${C[@]}" -r hisar -q clientId=hisar-portal --fields id --format csv --noquotes)
[[ -n "$ID" ]] || { echo "hisar-portal istemcisi yok" >&2; exit 1; }

U="$KC_PORTAL_CONTAINER_URL"
REDIRECTS="\"$U/api/auth/callback\",\"$U/api/auth/login\""
POST_LOGOUT="$U/*"
# Geliştirme adresleri yalnızca yerelde (3. tur Ö8: sunucuda make kc-portal üretim istemcisine eklemesin)
if [[ "${HISAR_ENV:-}" == "local" ]]; then
  REDIRECTS="\"http://localhost:8100/auth/callback\",\"http://localhost:8100/auth/login\",$REDIRECTS"
  POST_LOGOUT="http://localhost:5173/*##$POST_LOGOUT"
fi
"$K" update "clients/$ID" "${C[@]}" -r hisar \
  -s "redirectUris=[$REDIRECTS]" \
  -s "attributes.\"post.logout.redirect.uris\"=$POST_LOGOUT" \
  -s 'attributes."backchannel.logout.url"=http://portal-api:8100/auth/backchannel-logout'
# Oturum süreleri portal-api ile hizalı (PortalSettings.session_idle_s / session_max_s, docs/03 › Oturum).
# realm-hisar.json yalnızca ilk kurulumda içe alınır; var olan realm burada güncellenir.
"$K" update realms/hisar "${C[@]}" \
  -s "ssoSessionIdleTimeout=${KC_SSO_IDLE_S:-86400}" -s "ssoSessionMaxLifespan=${KC_SSO_MAX_S:-86400}" \
  -s loginTheme=hisar -s emailTheme=hisar \
  -s displayName=Fabreon -s displayNameHtml=Fabreon   # ADR-027; kamuya açık ad (ADR-090 eki): giriş başlığı ve e-postalar
echo "hisar-portal: konteyner adresleri ($U) + arka kanal portal-api; SSO oturumu ${KC_SSO_IDLE_S:-86400}/${KC_SSO_MAX_S:-86400} sn"

# Başvuru realm'inin giriş hatası (realm başına metin; tema bütün realm'lerde ortak): kurum üyesi buraya düşerse hesabı
# burada yok — "parola yanlış" yerine portalın e-posta adımına yönlendir (kurum realm'i e-postadan bulunur, YT1)
"$K" create realms/hisar/localization/tr "${C[@]}" -b "{\"invalidUserMessage\": \"E-posta ya da parola hatalı. Kurum hesabınla girmek için portalda e-postanı yazarak başla: $U/login\"}"
"$K" create realms/hisar/localization/en "${C[@]}" -b "{\"invalidUserMessage\": \"Invalid email or password. To sign in with your organization account, start by entering your email on the portal: $U/login\"}"
echo "başvuru realm'i: giriş hatası portalın e-posta adımını gösterir ($U/login)"

# Operatör konsolu istemcisi (hisar-ops realm'i): adresler yalnızca ilk içe aktarmada yazılıyordu; OPS_HOST /
# PROXY_PORT değişince (ör. VLAN'a açılınca) burada güncellenir.
: "${KC_OPS_CONTAINER_URL:?}"
OPS_ID=$("$K" get clients "${C[@]}" -r hisar-ops -q clientId=hisar-ops-console --fields id --format csv --noquotes)
if [[ -n "$OPS_ID" ]]; then
  "$K" update "clients/$OPS_ID" "${C[@]}" -r hisar-ops \
    -s "redirectUris=[\"$KC_OPS_CONTAINER_URL/api/auth/callback\"]" \
    -s "attributes.\"post.logout.redirect.uris\"=$KC_OPS_CONTAINER_URL/*"
  "$K" update realms/hisar-ops "${C[@]}" -s 'displayName=Fabreon Operatör' -s 'displayNameHtml=Fabreon Operatör'
  echo "hisar-ops-console: $KC_OPS_CONTAINER_URL"
fi

# Kurum SSO'su (ADR-034): portal token'ına Keycloak'ın `identity_provider` notu ve kurum sağlayıcısının grupları
# (idp_groups özniteliği); idempotent.
MAPPERS=$("$K" get "clients/$ID/protocol-mappers/models" "${C[@]}" -r hisar --fields name --format csv --noquotes)
if ! grep -qx identity_provider <<<"$MAPPERS"; then
  "$K" create "clients/$ID/protocol-mappers/models" "${C[@]}" -r hisar -s name=identity_provider \
    -s protocol=openid-connect -s protocolMapper=oidc-usersessionmodel-note-mapper \
    -s 'config."user.session.note"=identity_provider' -s 'config."claim.name"=identity_provider' \
    -s 'config."jsonType.label"=String' -s 'config."id.token.claim"=true' -s 'config."access.token.claim"=false'
fi
if ! grep -qx idp_groups <<<"$MAPPERS"; then
  "$K" create "clients/$ID/protocol-mappers/models" "${C[@]}" -r hisar -s name=idp_groups \
    -s protocol=openid-connect -s protocolMapper=oidc-usermodel-attribute-mapper \
    -s 'config."user.attribute"=idp_groups' -s 'config."claim.name"=idp_groups' -s 'config.multivalued=true' \
    -s 'config."jsonType.label"=String' -s 'config."id.token.claim"=true' -s 'config."access.token.claim"=false'
fi
echo "kurum SSO'su: portal token talepleri (identity_provider, idp_groups)"
