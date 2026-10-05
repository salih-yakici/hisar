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
  -s loginTheme=hisar -s emailTheme=hisar        # ADR-027 (themes/hisar compose ile bağlı)
echo "hisar-portal: konteyner adresleri ($U) + arka kanal portal-api; SSO oturumu ${KC_SSO_IDLE_S:-86400}/${KC_SSO_MAX_S:-86400} sn"
