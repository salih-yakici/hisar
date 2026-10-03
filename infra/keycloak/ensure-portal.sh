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
"$K" update "clients/$ID" "${C[@]}" -r hisar \
  -s "redirectUris=[\"http://localhost:8100/auth/callback\",\"http://localhost:8100/auth/login\",\"$U/api/auth/callback\",\"$U/api/auth/login\"]" \
  -s "attributes.\"post.logout.redirect.uris\"=http://localhost:5173/*##$U/*" \
  -s 'attributes."backchannel.logout.url"=http://portal-api:8100/auth/backchannel-logout'
echo "hisar-portal: konteyner adresleri ($U) + arka kanal portal-api"
