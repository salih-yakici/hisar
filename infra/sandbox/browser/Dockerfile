# Hisar sandbox tarayıcısı (TA, ADR-078): Playwright MCP (Microsoft, Apache-2.0) + Chromium, sabit sürüm + özet.
# Sandbox pod'unda sandboxd'nin yanında ikinci konteyner olarak çalışır; yalıtım şablonda (agent-sandbox, gVisor, Pod
# Security restricted, ağ politikası: giriş yalnızca sandbox-service'ten, çıkış yalnızca çıkış vekiline).
# Güncelleme = yeni imaj sürümü (hisar-sandbox-browser:N), taban en az iki haftalık sürüm.
FROM mcr.microsoft.com/playwright/mcp:v0.0.83@sha256:690763cbb437ee7233f538a953bb5390bf03791eb5c965b471e59d17a6132fcb

COPY start.mjs /hisar/start.mjs
ENV HOME=/tmp NODE_ENV=production
USER 10001:10001
WORKDIR /tmp
LABEL hisar-sandbox-browser.image="1"
ENTRYPOINT ["/usr/bin/tini", "-s", "--", "node", "/hisar/start.mjs"]
