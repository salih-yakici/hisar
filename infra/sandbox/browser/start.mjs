// Playwright MCP başlatıcısı (TA, ADR-078). Vekil belirteci claim'in ortamından gelir (HTTPS_PROXY,
// http://hisar:<belirteç>@<adres>); Chromium kimlikli vekil adresini kabul etmediği için Playwright'ın
// launchOptions.proxy alanına (sunucu + kullanıcı + parola) /tmp'deki yapılandırmayla verilir. Belirteç yoksa vekil de
// yok (pod'un ağ politikası zaten çıkışı kapatır). Sayfanın kendi araçları (WebMCP), görsel ve pdf kapalı.
import { spawn } from "node:child_process"
import { writeFileSync } from "node:fs"

const config = { browser: { launchOptions: {} } }
const raw = process.env.HTTPS_PROXY || ""
if (raw) {
  const url = new URL(raw)
  config.browser.launchOptions.proxy = {
    server: `http://${url.host}`,
    username: decodeURIComponent(url.username),
    password: decodeURIComponent(url.password),
  }
}
writeFileSync("/tmp/mcp-config.json", JSON.stringify(config), { mode: 0o600 })
const env = { ...process.env }
for (const k of ["HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy"]) delete env[k]
const child = spawn("node", ["/app/cli.js", "--config", "/tmp/mcp-config.json", "--headless", "--browser", "chromium",
  "--isolated", "--no-sandbox", "--no-webmcp", "--image-responses", "omit", "--port", "8931", "--host", "0.0.0.0",
  "--allowed-hosts", "*", "--output-dir", "/tmp/mcp", "--timeout-navigation", "30000"], { stdio: "inherit", env })
for (const sig of ["SIGTERM", "SIGINT"]) process.on(sig, () => child.kill(sig))
child.on("exit", (code) => process.exit(code ?? 1))
