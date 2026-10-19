/** KK2 kabul ölçütü (ADR-072): kullanıcı başına OAuth — yönetici "Her kullanıcı kendi hesabı" kipinde bağlantı açar
 * (DCR desteklemeyen sistem: istemci bilgisi elle, K4) → "Hesabımı bağla" → bağlı sistemin girişi (yerel Keycloak
 * deneme alanı) → portala dönüş, araçlar onun hesabıyla okunur, katalogdaki kurum içi kart onaylı → asistan çağrısı
 * kullanıcının adına → hesabı kaldırınca çağrı "hesabını bağla"ya düşer.
 *
 * Geliştirme ortamı gerekir: MCP_DEV_HOSTS=mcp-demo,host.docker.internal (docs/04), deneme MCP ucu
 * `scripts.dev_oauth_mcp` (bu test başlatır). Yetki sunucusu her yerden aynı adla görünsün diye tarayıcıda
 * host.docker.internal → 127.0.0.1. Deneme alanı ve bağlantı sonda silinir. */
import { type ChildProcess, execFileSync, spawn } from "node:child_process"
import { expect, test } from "@playwright/test"

import { expectNoHorizontalScroll, snap } from "./support.ts"

const CSRF = { "X-Hisar-CSRF": "1" }
test.use({ launchOptions: { args: ["--host-resolver-rules=MAP host.docker.internal 127.0.0.1"] } })
const REALM = "kk-e2e"
const PORT = 8771
const PORTAL = process.env.E2E_BASE_URL ?? "http://localhost:5173"

/** Keycloak deneme alanı: yönetim kimliği konteyner ortamından okunur, ana makinenin komut satırına düşmez. */
function keycloak(script: string, env: Record<string, string> = {}): string {
  const flags = Object.keys(env).flatMap((k) => ["-e", k])
  return execFileSync(
    "docker",
    ["compose", "--project-directory", "../infra", "exec", "-T", ...flags, "keycloak", "bash", "-c", script],
    { stdio: "pipe", timeout: 60_000, env: { ...process.env, ...env } }
  )
    .toString()
    .trim()
}

const LOGIN =
  'K=/opt/keycloak/bin/kcadm.sh; C="--config /tmp/kk-e2e.config"; ' +
  '$K config credentials $C --server http://localhost:8080 --realm master --user "$KC_BOOTSTRAP_ADMIN_USERNAME" ' +
  '--password "$KC_BOOTSTRAP_ADMIN_PASSWORD" >/dev/null; '

function createRealm(password: string): string {
  keycloak(LOGIN + `$K delete realms/${REALM} $C >/dev/null 2>&1; true`)
  return keycloak(
    LOGIN +
      `$K create realms $C -s realm=${REALM} -s enabled=true -s sslRequired=none ` +
      `-s attributes.frontendUrl=http://host.docker.internal:8180 >/dev/null; ` +
      `$K create users $C -r ${REALM} -s username=ayse -s enabled=true -s emailVerified=true ` +
      `-s email=ayse@kk-e2e.test -s firstName=Ayşe -s lastName=Deneme >/dev/null; ` +
      `$K set-password $C -r ${REALM} --username ayse --new-password "$E2E_PW"; ` +
      `ID=$($K create clients $C -r ${REALM} -s clientId=hisar-e2e -s publicClient=false ` +
      `-s standardFlowEnabled=true -s "redirectUris=[\\"$E2E_REDIRECT\\"]" -i); ` +
      `$K get clients/$ID/client-secret $C -r ${REALM} --fields value --format csv --noquotes`,
    { E2E_PW: password, E2E_REDIRECT: `${PORTAL}/api/mcp/oauth/callback` }
  )
}

async function startMcp(): Promise<ChildProcess> {
  const child = spawn(
    "uv",
    [
      "--directory",
      "../backend",
      "run",
      "python",
      "-m",
      "scripts.dev_oauth_mcp",
      "--realm",
      REALM,
      "--port",
      String(PORT),
    ],
    { stdio: "ignore" }
  )
  for (let i = 0; i < 60; i++) {
    try {
      if ((await fetch(`http://localhost:${PORT}/mcp`, { method: "POST" })).status === 401) return child
    } catch {
      // henüz açılmadı
    }
    await new Promise((r) => setTimeout(r, 500))
  }
  child.kill()
  throw new Error("deneme MCP ucu açılmadı")
}

test("kullanıcı başına OAuth: kendi hesabını bağla → araçlar ve çağrı onun adına → kaldır", async ({ page }, info) => {
  test.setTimeout(420_000)
  const name = `Kişisel deneme ${info.project.name}`
  const password = `Ayse-${Date.now().toString(36)}-A1!`
  const secret = createRealm(password)
  const mcp = await startMcp()
  const cleanup: (() => Promise<unknown>)[] = []
  try {
    const stale = (await (await page.request.get("/api/mcp/connections")).json()) as { id: string; name: string }[]
    for (const c of stale.filter((x) => x.name === name))
      await page.request.delete(`/api/mcp/connections/${c.id}`, { headers: CSRF })

    // 1. Yönetici: Kendi MCP sunucun → "Her kullanıcı kendi hesabı" + istemci bilgisi elle
    await page.goto("/mcp")
    await page.getByRole("button", { name: "Bağlantı ekle" }).first().click()
    const dialog = page.getByRole("dialog")
    await dialog.getByRole("button", { name: /Kendi MCP sunucun/ }).click()
    await dialog.getByLabel("Bağlantı adı").fill(name)
    await dialog.getByLabel("MCP adresi").fill(`http://host.docker.internal:${PORT}/mcp`)
    await dialog.getByLabel("Kimin hesabıyla çalışsın").selectOption("user")
    await expect(dialog.getByLabel("Belirteç", { exact: true })).toHaveCount(0) // kurum kimliği yok
    await dialog.getByText("OAuth istemci bilgisi (isteğe bağlı)").click()
    await dialog.getByLabel("İstemci kimliği (client ID)").fill("hisar-e2e")
    await dialog.getByLabel("İstemci sırrı (client secret)").fill(secret)
    await dialog
      .getByLabel("Yetki adresi (isteğe bağlı)")
      .fill(`http://host.docker.internal:8180/realms/${REALM}/protocol/openid-connect/auth`)
    await dialog
      .getByLabel("Belirteç adresi (isteğe bağlı)")
      .fill(`http://host.docker.internal:8180/realms/${REALM}/protocol/openid-connect/token`)
    await dialog.getByLabel("Kapsamlar (isteğe bağlı)").fill("openid")
    await expectNoHorizontalScroll(page)
    await snap(page, info, "k1-kisisel-hesap-formu")
    await dialog.getByRole("button", { name: "Bağlantı başvurusu yap" }).click()
    await expect(page.getByText("Araçları okumak için listede", { exact: false })).toBeVisible()
    const row = page.getByRole("list", { name: "Bağlantılar" }).locator("li").filter({ hasText: name })
    await expect(row).toContainText("Kişisel hesap")
    await expect(row.getByRole("button", { name: `${name} kimlik bilgisini güncelle` })).toHaveCount(0)
    const connection = (
      (await (await page.request.get("/api/mcp/connections")).json()) as { id: string; name: string; slug: string }[]
    ).find((c) => c.name === name)!
    cleanup.unshift(() => page.request.delete(`/api/mcp/connections/${connection.id}`, { headers: CSRF }))

    // 2. Hesabımı bağla → bağlı sistemin girişi → portala dönüş
    await row.getByRole("button", { name: `${name} için hesabımı bağla` }).click()
    await expect(page).toHaveURL(new RegExp(`host.docker.internal:8180/realms/${REALM}/`))
    await page.getByRole("textbox", { name: "Username or email" }).fill("ayse")
    await page.getByRole("textbox", { name: "Password", exact: true }).fill(password)
    await page.getByRole("button", { name: "Sign In" }).click()
    await expect(page.getByText("Hesabın bağlandı.", { exact: false })).toBeVisible()
    await expect(page).not.toHaveURL(/hesap=/) // sonuç sorgusu temizlendi
    // Katalogdaki kurum içi kart: araç listesi yöneticinin hesabıyla okundu, bağlantı onaylı
    await expect(row).toContainText("Onaylandı")
    await row.getByRole("button", { name: `${name} araçları` }).click()
    const tools = page.getByRole("dialog")
    const kimBen = tools.getByRole("listitem").filter({ hasText: "kim_ben" })
    await expect(kimBen).toContainText("Okuma")
    await kimBen.getByRole("checkbox").check()
    await snap(page, info, "k2-kisisel-hesap-araclar")
    await tools.getByRole("button", { name: "Araçları kaydet" }).click()
    await expect(page.getByText("Araçlar güncellendi.")).toBeVisible()
    await expect(row).toContainText("1 kişi kendi hesabını bağladı") // KK3: yönetici görünümü (belirteç yok)

    // 3. Asistan çağrısı kullanıcının kendi hesabıyla
    const created = await page.request.post("/api/assistants", {
      data: {
        name: `Kim ben ${info.project.name}`,
        definition: {
          model: "strong",
          tools: [],
          temperature: 0,
          system_prompt: "Her soruda önce kim_ben aracını çağır, sonra kullanıcı adını tek cümleyle yaz.",
          mcp: [connection.slug],
        },
      },
      headers: CSRF,
    })
    const assistant = (await created.json()) as { id: string }
    cleanup.unshift(() => page.request.delete(`/api/assistants/${assistant.id}`, { headers: CSRF }))
    await page.request.post(`/api/assistants/${assistant.id}/publish`, { data: { note: "İlk" }, headers: CSRF })
    type Step = { tool: string; ok: boolean; error?: string | null; link?: string | null }
    const ask = async (ok: (s: Step[]) => boolean) => {
      let steps: Step[] = []
      for (let i = 0; i < 3 && !ok(steps); i++) {
        const r = await page.request.post(`/api/assistants/${assistant.id}/chat`, {
          data: { messages: [{ role: "user", content: "Bağlı sistemde ben kimim?" }] },
          headers: CSRF,
          timeout: 200_000,
        })
        steps = ((await r.json()) as { steps?: Step[] }).steps ?? []
      }
      return steps
    }
    const linked = await ask((s) => s.some((x) => x.tool.endsWith("/kim_ben") && x.ok))
    expect(linked.some((x) => x.tool.endsWith("/kim_ben") && x.ok)).toBe(true)

    // 4. Bağlı hesaplarım (KK3): kullanıcı menüsünden; kaldırınca çağrı "hesabını bağla"ya düşer (kısa adıyla)
    await page.getByRole("button", { name: "Hesap" }).click()
    await page.getByRole("menuitem", { name: "Bağlı hesaplarım" }).click()
    await expect(page.getByRole("heading", { name: "Bağlı hesaplarım", level: 1 })).toBeVisible()
    const mine = page.getByRole("list", { name: "Bağlı hesaplarım" }).locator("li").filter({ hasText: name })
    await expect(mine).toContainText("Bağlı")
    await expectNoHorizontalScroll(page)
    await snap(page, info, "k3-bagli-hesaplarim")
    await mine.getByRole("button", { name: `${name} hesabımı kaldır` }).click()
    await expect(page.getByText(`“${name}” hesabın kaldırıldı.`)).toBeVisible()
    await expect(mine).toContainText("Bağlı değil")
    await expect(mine.getByRole("button", { name: "Hesabımı bağla" })).toBeVisible()
    const unlinked = await ask((s) => s.some((x) => x.error === "auth_required"))
    expect(unlinked.find((x) => x.error === "auth_required")?.link).toBe(connection.slug)
  } finally {
    for (const step of cleanup) await step()
    mcp.kill()
    keycloak(LOGIN + `$K delete realms/${REALM} $C >/dev/null 2>&1; true`)
  }
})
