/** OT O3 kabul ölçütü (ADR-075): kademe 3 — kurum kuralı "Görevde kendisi yapsın" + kullanıcı kimlikli bağlantı +
 * yayındaki sürümün değerlendirmesi (3 tekrar) → görev ayrıntısında şartlar tutar → "Onaya gönder" → ikinci yönetici
 * Onay istekleri'nden onaylar → imzalı olay → yazma onaysız yapılır, geçmişte "Kendisi yaptı".
 *
 * Gerekenler: mcp-oauth.spec ile aynı (MCP_DEV_HOSTS=mcp-demo,host.docker.internal, deneme MCP ucu bu testte), Mailpit. */
import { execFileSync } from "node:child_process"
import { createHmac } from "node:crypto"
import { expect, test } from "@playwright/test"

import { createRealm, dropRealm, startMcp } from "./oauth-support.ts"
import { expectNoHorizontalScroll, removeAssistant, signInInvited, snap, waitForMailLink } from "./support.ts"

const CSRF = { "X-Hisar-CSRF": "1" }
test.use({ launchOptions: { args: ["--host-resolver-rules=MAP host.docker.internal 127.0.0.1"] } })
const REALM = "ot3-e2e"
const PORT = 8772
type Run = { id: string; status: string; auto: string[] }

test("kademe 3: şartlar → onaya gönder → ikinci yönetici onaylar → olay → kendisi yaptı", async ({
  page,
  browser,
}, info) => {
  test.setTimeout(900_000)
  const tag = `${info.project.name}-${Date.now().toString(36)}`
  const name = `Notlar ${tag}`
  const password = `Ayse-${tag}-A1!`
  const secret = createRealm(REALM, password)
  const mcp = await startMcp(REALM, PORT)
  const cleanup: (() => Promise<unknown>)[] = []
  const other = await browser.newContext({ storageState: { cookies: [], origins: [] } })
  try {
    // İkinci yönetici (dört göz)
    const second = `e2e-ot3-${tag}@portal.test`
    const invited = await page.request.post("/api/users", { data: { email: second, role: "owner" }, headers: CSRF })
    expect(invited.status()).toBe(201)
    // Kalırsa kurumda iki sahip olur: sonraki projede "son sahip" denetimi sahibi düşürür
    const secondId = ((await invited.json()) as { id: string }).id
    cleanup.push(() => page.request.delete(`/api/users/${secondId}`, { headers: CSRF }))
    const invite = await waitForMailLink(
      second,
      /http:\/\/localhost:8180\/realms\/hisar\/login-actions\/action-token\S+/
    )

    // Kullanıcı kimlikli bağlantı + hesabı bağla + yazma aracı
    const created = await page.request.post("/api/mcp/connections", {
      data: {
        name,
        catalog_slug: "org-api", // "Kendi MCP sunucun" kartı (kurum içi: hesap bağlanınca onaylı)
        url: `http://host.docker.internal:${PORT}/mcp`,
        auth: "none", // kişisel hesap: kurum kimliği yok (portal formuyla aynı)
        identity_mode: "user",
        oauth_client: {
          client_id: "hisar-e2e",
          client_secret: secret,
          authorization_endpoint: `http://host.docker.internal:8180/realms/${REALM}/protocol/openid-connect/auth`,
          token_endpoint: `http://host.docker.internal:8180/realms/${REALM}/protocol/openid-connect/token`,
          scopes: ["openid"],
        },
      },
      headers: CSRF,
    })
    expect(created.status(), await created.text()).toBe(201)
    const connection = (await created.json()) as { id: string; slug: string }
    cleanup.unshift(() => page.request.delete(`/api/mcp/connections/${connection.id}`, { headers: CSRF }))
    await page.goto("/tools")
    const row = page.getByRole("list", { name: "Bağladıkların" }).locator("li").filter({ hasText: name })
    await row.getByRole("button").click()
    await page.getByRole("dialog", { name, exact: true }).getByRole("button", { name: "Hesabımı bağla" }).click()
    await page.getByRole("textbox", { name: "Username or email" }).fill("ayse")
    await page.getByRole("textbox", { name: "Password", exact: true }).fill(password)
    await page.getByRole("button", { name: "Sign In" }).click()
    await expect(page.getByText("Hesabın bağlandı.", { exact: false })).toBeVisible()
    await expect(row).toContainText("Kişisel hesapla çalışır")
    await expect
      .poll(
        async () => {
          const r = await page.request.get(`/api/mcp/connections/${connection.id}/tools`) // yöneticinin hesabıyla okunur
          return r.ok()
            ? ((await r.json()) as { tools: { name: string }[] }).tools.map((x) => x.name).sort()
            : [r.status()]
        },
        { timeout: 60_000 }
      )
      .toEqual(["kim_ben", "not_ekle"])
    const tools = await page.request.put(`/api/mcp/connections/${connection.id}/tools`, {
      data: { tools: ["kim_ben"], write_tools: ["not_ekle"] },
      headers: CSRF,
    })
    expect(tools.status(), await tools.text()).toBe(200)

    // Kurum kuralı: "Görevde kendisi yapsın" (portal formundan)
    await page.goto("/tools?tab=rules")
    await page
      .getByRole("button", { name: /Kural ekle|İlk kuralı ekle/ })
      .first()
      .click()
    const ruleDialog = page.getByRole("dialog")
    await ruleDialog.getByLabel("Kural adı").fill(`E2E notları ${tag}`)
    await ruleDialog.getByLabel("Bağlantı").selectOption({ label: name })
    await ruleDialog.getByLabel("Araç", { exact: true }).selectOption("not_ekle")
    await ruleDialog.getByRole("button", { name: "Koşul ekle" }).click()
    await ruleDialog.getByLabel("1. koşulun alanı").fill("metin")
    await ruleDialog.getByLabel("1. koşulun işlemi").selectOption("starts_with")
    await ruleDialog.getByLabel("1. koşulun değeri").fill("E2E")
    await ruleDialog.getByRole("radio", { name: "Görevde kendisi yapsın" }).check()
    await expect(ruleDialog.getByRole("checkbox", { name: "Otonom görev" })).toBeChecked()
    await snap(page, info, "o1-kural-kendisi-yapsin")
    await ruleDialog.getByRole("button", { name: "Kuralı ekle" }).click()
    await expect(page.getByText("Kural eklendi.")).toBeVisible()

    // Asistan + değerlendirme (yayındaki sürüm, 3 tekrar, her soruda not_ekle beklenir)
    const a = await page.request.post("/api/assistants", {
      data: {
        name: `Not görevlisi ${tag}`,
        definition: {
          model: "strong",
          tools: [],
          temperature: 0,
          max_tool_calls: 3,
          system_prompt:
            "Sen not asistanısın. İstenen notu soru sormadan HEMEN not_ekle aracıyla ekle (metin alanına notu aynen yaz). Kısa cevap ver.",
          mcp: [connection.slug],
          mcp_write: true,
        },
      },
      headers: CSRF,
    })
    const assistant = (await a.json()) as { id: string }
    cleanup.unshift(() => removeAssistant(page, assistant.id))
    await page.request.post(`/api/assistants/${assistant.id}/publish`, { data: { note: "İlk" }, headers: CSRF })
    const cases = [1, 2, 3].map((i) => ({
      question: `Şu notu ekle: E2E deneme ${i}`,
      expect_tools: [{ tool: "not_ekle", args: {}, min: 1 }],
    }))
    await page.request.put(`/api/assistants/${assistant.id}/eval/cases`, { data: { cases }, headers: CSRF })
    let gate = { passed: false }
    for (let attempt = 0; attempt < 2 && !gate.passed; attempt++) {
      const run = await page.request.post(`/api/assistants/${assistant.id}/eval/runs`, {
        data: { target: "production", repeats: 3 },
        headers: CSRF,
      })
      const runId = ((await run.json()) as { id: string }).id
      await expect
        .poll(
          async () =>
            (
              (await (await page.request.get(`/api/assistants/${assistant.id}/eval/runs/${runId}`)).json()) as {
                run: { status: string }
              }
            ).run.status,
          { timeout: 400_000, intervals: [5000] }
        )
        .toBe("done")
      const t0 = await page.request.post("/api/tasks", {
        data: { name: `geçici ${tag}`, assistant_id: assistant.id, instructions: "x", cron: "0 3 1 1 *", level: 2 },
        headers: CSRF,
      })
      const probe = (await t0.json()) as { id: string }
      gate = (await (await page.request.get(`/api/tasks/${probe.id}/autonomy`)).json()) as { passed: boolean }
      await page.request.delete(`/api/tasks/${probe.id}`, { headers: CSRF })
    }
    expect(gate.passed).toBe(true)

    // Görev (kademe 2) → ayrıntıda şartlar → Onaya gönder
    const t = await page.request.post("/api/tasks", {
      data: {
        name: `Not görevi ${tag}`,
        assistant_id: assistant.id,
        instructions: "Olay verisindeki notu not_ekle aracıyla ekle.",
        cron: "0 3 1 1 *",
        notify: "none",
        level: 2,
      },
      headers: CSRF,
    })
    const task = (await t.json()) as { id: string }
    cleanup.unshift(() => page.request.delete(`/api/tasks/${task.id}`, { headers: CSRF }))
    await page.goto(`/tasks/${task.id}`)
    const section = page.getByRole("region", { name: /Kendisi yapsın/ })
    await expect(section.getByRole("list", { name: "Şartlar" }).locator("li")).toHaveCount(4)
    await expect(section).not.toContainText("(tutmuyor)")
    await expectNoHorizontalScroll(page)
    await snap(page, info, "o2-kademe3-sartlar")
    await section.getByRole("button", { name: "Onaya gönder" }).click()
    await expect(page.getByText("Onay isteği gönderildi", { exact: false })).toBeVisible()
    await expect(section.getByRole("status")).toContainText("Onay bekliyor") // bekleyen istek, sahibi geri çekebilir
    await expect(section.getByRole("button", { name: "İsteği geri çek" })).toBeVisible()
    await snap(page, info, "o2b-kademe3-bekliyor")

    // İkinci yönetici onaylar
    const otherPage = await other.newPage()
    await signInInvited(otherPage, second, `Onay-${tag}-A1!`, invite)
    await otherPage.goto("/approvals")
    const item = otherPage
      .getByRole("list", { name: "Bekleyen istekler" })
      .getByRole("listitem")
      .filter({ hasText: `Not görevi ${tag}` })
    await expect(item).toContainText("Görev kendisi yapsın (kademe 3–4)")
    await item.getByRole("button", { name: `Not görevi ${tag} isteğini onayla` }).click()
    await expect(otherPage.getByText(/onaylandı/i).first()).toBeVisible()
    await page.reload()
    await expect(section.getByText("Kurallara uyanlar")).toBeVisible()

    // İmzalı olay → kendisi yaptı
    await page.getByRole("button", { name: "İmzalı tetiği aç" }).click()
    const shown = page.getByRole("status").filter({ hasText: "Yalnızca şimdi görünür" })
    await expect(shown).toBeVisible()
    const [url, signing] = await shown.locator("code").allInnerTexts()
    const fire = async (note: string) => {
      const raw = JSON.stringify({ not: note })
      const ts = Math.floor(Date.now() / 1000)
      const v1 = createHmac("sha256", signing).update(`${ts}.${raw}`).digest("hex")
      const sent = await page.request.post(url, {
        data: raw,
        headers: { "Content-Type": "application/json", "X-Hisar-Signature": `t=${ts},v1=${v1}` },
      })
      expect(sent.status()).toBe(202)
    }
    let done: Run | undefined
    for (let attempt = 0; attempt < 3 && !done?.auto.length; attempt++) {
      await fire(`E2E otomatik ${attempt}`)
      await expect
        .poll(
          async () => {
            const runs = (await (await page.request.get(`/api/tasks/${task.id}/runs`)).json()) as Run[]
            done = runs.length > attempt && !["queued", "running"].includes(runs[0].status) ? runs[0] : undefined
            return done?.status ?? "wait"
          },
          { timeout: 200_000, intervals: [3000] }
        )
        .not.toBe("wait")
    }
    expect(done?.auto.length).toBeGreaterThan(0)
    await page.reload()
    const history = page.getByRole("list", { name: "Görev geçmişi" })
    await expect(history.getByText("Kendisi yaptı").first()).toBeVisible()
    await expectNoHorizontalScroll(page)
    await snap(page, info, "o3-kendisi-yapti")

    // OT O4 — kademe 4: kurum sahibi tam otonomiyi açar, pilot eşikleri kurum bazında gevşetilir (operatör aracı),
    // ikinci kurum sahibi onaylar; kurala uymayan olay da onaysız yapılır
    const me = (await (await page.request.get("/api/auth/me")).json()) as { tenant: { id: string } }
    for (const [key, value] of [
      ["task_full_min_days", "0"],
      ["task_full_min_auto_writes", "1"],
      ["task_full_min_score", "90"],
    ])
      // SG F1: operatör komutu ops-api kapsayıcısında (veritabanına kasanın geçici kullanıcısıyla)
      execFileSync(
        "docker",
        [
          "compose",
          "--env-file",
          "../infra/.env",
          "-f",
          "../infra/compose.yml",
          "exec",
          "-T",
          "ops-api",
          "python",
          "-m",
          "apps.ops_api.commands.limits",
          "set",
          me.tenant.id,
          key,
          value,
          "--reason",
          "e2e pilot",
        ],
        { stdio: "pipe", timeout: 90_000 }
      )
    await page.goto("/tasks")
    const allow = page.getByRole("switch", { name: "Tam otonomiye izin ver" })
    await expect(allow).toBeVisible()
    if ((await allow.getAttribute("aria-checked")) !== "true") {
      // iki boyut aynı kurumda koşar: öbürü açmış olabilir
      await allow.click()
      await expect(page.getByText("Tam otonomiye izin verildi.")).toBeVisible()
    }
    await expect(allow).toHaveAttribute("aria-checked", "true")
    await expectNoHorizontalScroll(page)
    await snap(page, info, "o4-gorevler-tam-otonomi")
    await page.goto(`/tasks/${task.id}`)
    await expect(
      section.getByRole("heading", { name: "Bütün yazmaları kendisi yapması için (kademe 4)" })
    ).toBeVisible()
    await expect(section).not.toContainText("(tutmuyor)")
    await section.getByRole("button", { name: "Onaya gönder" }).click()
    await expect(page.getByText("Başka bir kurum sahibi onaylayınca", { exact: false })).toBeVisible()
    await otherPage.goto("/approvals")
    await item.getByRole("button", { name: `Not görevi ${tag} isteğini onayla` }).click()
    await expect(otherPage.getByText(/onaylandı/i).first()).toBeVisible()
    await page.reload()
    await expect(section.getByText("Bütün yazmalar")).toBeVisible()
    const before = ((await (await page.request.get(`/api/tasks/${task.id}/runs`)).json()) as Run[]).length
    let full: Run | undefined
    for (let attempt = 0; attempt < 3 && !full?.auto.length; attempt++) {
      await fire(`Pilot notu ${attempt}`) // "E2E" ile başlamıyor: kademe 3 kuralı tutmaz, kademe 4'te yine onaysız
      await expect
        .poll(
          async () => {
            const runs = (await (await page.request.get(`/api/tasks/${task.id}/runs`)).json()) as Run[]
            full =
              runs.length > before + attempt && !["queued", "running"].includes(runs[0].status) ? runs[0] : undefined
            return full?.status ?? "wait"
          },
          { timeout: 200_000, intervals: [3000] }
        )
        .not.toBe("wait")
    }
    expect(full?.auto.length).toBeGreaterThan(0)
    await page.reload()
    await expect(section.getByText("Bütün yazmalar")).toBeVisible()
    await expect(history.getByText("Kendisi yaptı").nth(1)).toBeVisible() // kademe 3 ve kademe 4 koşuları
    await expectNoHorizontalScroll(page)
    await snap(page, info, "o4-kademe4-kendisi-yapti")
  } finally {
    for (const step of cleanup) await step()
    await other.close()
    mcp.kill()
    dropRealm(REALM)
  }
})
