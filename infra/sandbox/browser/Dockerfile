# Hisar sandbox tarayıcısı (TA, ADR-078): Playwright MCP (Microsoft, Apache-2.0) + Chromium, sabit sürüm + özet.
# Sandbox pod'unda sandboxd'nin yanında ikinci konteyner olarak çalışır; yalıtım şablonda (agent-sandbox, gVisor, Pod
# Security restricted, ağ politikası: giriş yalnızca sandbox-service'ten, çıkış yalnızca çıkış vekiline).
# Güncelleme = yeni imaj sürümü (hisar-sandbox-browser:N), taban en az iki haftalık sürüm.
FROM mcr.microsoft.com/playwright/mcp:v0.0.86@sha256:2dfc17e08e8db54678ec965ce9ffb4100be0aa68135774d761bac9035ceb6668

COPY start.mjs /hisar/start.mjs
ENV HOME=/tmp NODE_ENV=production
USER 10001:10001
WORKDIR /tmp
LABEL hisar-sandbox-browser.image="2"
ENTRYPOINT ["/usr/bin/tini", "-s", "--", "node", "/hisar/start.mjs"]
