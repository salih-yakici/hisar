# Hisar sandbox tarayıcısı (TA, ADR-078): Playwright MCP (Microsoft, Apache-2.0) + Chromium, sabit sürüm + özet.
# Sandbox pod'unda sandboxd'nin yanında ikinci konteyner olarak çalışır; yalıtım şablonda (agent-sandbox, gVisor, Pod
# Security restricted, ağ politikası: giriş yalnızca sandbox-service'ten, çıkış yalnızca çıkış vekiline).
# Güncelleme = yeni imaj sürümü (hisar-sandbox-browser:N); taban en az 14 (yükseltirken elle bakılır), en çok 45
# günlük (gecelik iş denetler: infra/security/browser_base_age.py; ADR-078 ek 2). Beklenen Chromium sürümü yalnızca
# burada yazılır.
FROM mcr.microsoft.com/playwright/mcp:v0.0.88@sha256:e2b408bd18452f9fcdbdda0d00c8377c430aaa6525cdc647e06557e4ec240fd3

ARG CHROMIUM=160.0.8195.19
# npm ve npx çalışırken kullanılmaz (start.mjs yalnızca node çağırır): silinir. Chromium beklenen sürümde değilse
# derleme durur; make sandbox-browser-check sürümü imaj etiketinden yazar.
USER root
RUN rm -rf /usr/local/lib/node_modules/npm /usr/local/bin/npm /usr/local/bin/npx \
 && found="$(/ms-playwright/chromium-*/chrome-linux*/chrome --version)" \
 && case "$found " in *" $CHROMIUM "*) echo "$found";; *) echo "Chromium $CHROMIUM bekleniyordu: $found" >&2; exit 1;; esac

COPY start.mjs /hisar/start.mjs
ENV HOME=/tmp NODE_ENV=production
USER 10001:10001
WORKDIR /tmp
LABEL hisar-sandbox-browser.image="3" hisar-sandbox-browser.chromium="$CHROMIUM"
ENTRYPOINT ["/usr/bin/tini", "-s", "--", "node", "/hisar/start.mjs"]
