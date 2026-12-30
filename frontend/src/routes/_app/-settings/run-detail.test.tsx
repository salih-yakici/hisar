/** Ayarlar › Kurum › Koşu ayrıntısı kaydı (KAY): dört durum, PUT gövdesi, kurumun aralığı, kurulum kapalıyken açılamaması,
 * sohbet notunun okuduğu kurum bilgisinin yenilenmesi; izinsiz kişide kart yok. */
import { screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it, vi } from "vitest"

import { PENDING, apiError, me, renderRoute, stubApi } from "@/test/app-router"

const PAGE = "/settings?section=org"
const URL = "/settings/run-detail"
const TENANT = {
  "/tenants/me": { id: "t1", name: "Örnek A.Ş.", timezone: "UTC", limits: { api_run_retention_days: 45 } },
}
const TITLE = { name: "Koşu ayrıntısı kaydı" }
const DAYS = { name: "Saklama süresi (gün)" }
const CLOSED = "Koşu ayrıntısı kaydı bu kurulumda kapalı. Açılması için operatöre başvur."
const user = (installed = true) => ({
  ...me(["analytics.run_detail.settings"]),
  features: { ...me([]).features, run_detail: installed },
})
const setting = (allowed: boolean, retention_days = 30) => ({
  allowed,
  retention_days,
  retention_min: 7,
  retention_max: 90,
})
const calls = (fetch: ReturnType<typeof stubApi>, path: string, method = "GET") =>
  fetch.mock.calls.filter(
    ([url, init]: unknown[]) =>
      String(url).endsWith(path) && ((init as RequestInit | undefined)?.method ?? "GET") === method
  ) as unknown as [string, RequestInit][]
const puts = (fetch: ReturnType<typeof stubApi>) =>
  calls(fetch, URL, "PUT").map(([, init]) => JSON.parse(String(init.body)) as unknown)
const card = async () => within(await screen.findByRole("region", TITLE))
const save = () => screen.queryByRole("button", { name: "Kaydet" })

afterEach(() => vi.unstubAllGlobals())

describe("Ayarlar › Kurum › Koşu ayrıntısı kaydı", () => {
  it("yükleniyor: anahtar yerine iskelet", async () => {
    stubApi({ ...TENANT, [URL]: PENDING })
    await renderRoute(PAGE, user())
    expect((await card()).getByRole("status")).toBeInTheDocument()
    expect(screen.queryByRole("switch", TITLE)).toBeNull()
  })

  it("hata: Türkçe mesaj ve tekrar dene", async () => {
    stubApi({ ...TENANT, [URL]: apiError(403, "forbidden") })
    await renderRoute(PAGE, user())
    const alert = await (await card()).findByRole("alert")
    expect(alert).toHaveTextContent("Bu işlem için yetkin yok")
    expect(within(alert).getByRole("button", { name: "Tekrar dene" })).toBeInTheDocument()
  })

  it("kapalı: yalnız anahtar ve ne saklandığı; açınca kaydetmeden önce uyarı görünür", async () => {
    let saved = setting(false)
    const fetch = stubApi({ ...TENANT, [URL]: () => saved })
    await renderRoute(PAGE, user())
    const toggle = await screen.findByRole("switch", TITLE)
    expect(toggle).not.toBeChecked()
    expect(toggle).toHaveAccessibleDescription(/Kullanıcının sorusu ve asistanın cevabı bu kayda yazılmaz\.$/)
    expect(screen.queryByRole("spinbutton", DAYS)).toBeNull()
    expect(save()).toBeNull()

    const events = userEvent.setup()
    await events.click(toggle)
    expect(screen.getByRole("note")).toHaveTextContent(/^Açmadan önceTC kimlik no, IBAN/)
    expect(screen.getByRole("spinbutton", DAYS)).toHaveAccessibleDescription(
      "7–90 arası, varsayılan 30. Süre dolunca silinir."
    )
    expect(puts(fetch)).toEqual([])
    const before = calls(fetch, "/tenants/me").length
    saved = setting(true)
    await events.click(screen.getByRole("button", { name: "Kaydet" }))
    expect(await screen.findByText("Koşu ayrıntısı kaydı açıldı.")).toBeInTheDocument()
    expect(puts(fetch)).toEqual([{ allowed: true, retention_days: 30 }])
    await waitFor(() => expect(save()).toBeNull())
    await waitFor(() => expect(calls(fetch, "/tenants/me").length).toBeGreaterThan(before)) // sohbet notu
  })

  it("açık: kim görebilir ve görev koşularının süresi; aralık dışı gün gönderilmez, geçerli gün gönderilir", async () => {
    let saved = setting(true)
    const fetch = stubApi({ ...TENANT, [URL]: () => saved })
    await renderRoute(PAGE, user())
    const days = await screen.findByRole("spinbutton", DAYS)
    expect(screen.getByText(/izni olan roller\. Başlangıçta yalnız kurum sahibi\./)).toBeInTheDocument()
    expect(await screen.findByText(/görev kaydıyla birlikte silinir \(şu an 45 gün\)/)).toBeInTheDocument()
    expect(
      screen.getByText(/yeni kayıt yazılmaz; var olanlar süresi dolana kadar görülebilir, sonra silinir\.$/)
    ).toBeInTheDocument()
    expect(screen.getByText("Çalışan sohbetini silse de kayıt süresi dolana kadar kalır.")).toBeInTheDocument()

    const events = userEvent.setup()
    for (const bad of ["6", "91", ""]) {
      await events.clear(days)
      if (bad) await events.type(days, bad)
      await events.click(screen.getByRole("button", { name: "Kaydet" }))
      expect(await screen.findByText("7 ile 90 arasında bir sayı yaz.")).toBeInTheDocument()
    }
    expect(puts(fetch)).toEqual([])
    await events.clear(days)
    await events.type(days, "60")
    saved = setting(true, 60)
    await events.click(screen.getByRole("button", { name: "Kaydet" }))
    expect(await screen.findByText("Saklama süresi kaydedildi.")).toBeInTheDocument()
    expect(puts(fetch)).toEqual([{ allowed: true, retention_days: 60 }])
  })

  it("kapatınca yarım kalan gün kaydı engellemez, kayıtlı gün gider", async () => {
    let saved = setting(true, 45)
    const fetch = stubApi({ ...TENANT, [URL]: () => saved })
    await renderRoute(PAGE, user())
    const events = userEvent.setup()
    await events.clear(await screen.findByRole("spinbutton", DAYS))
    await events.click(screen.getByRole("switch", TITLE))
    saved = setting(false, 45)
    await events.click(screen.getByRole("button", { name: "Kaydet" }))
    expect(await screen.findByText("Koşu ayrıntısı kaydı kapatıldı.")).toBeInTheDocument()
    expect(puts(fetch)).toEqual([{ allowed: false, retention_days: 45 }])
  })

  it("kurulumda kapalı: kart görünür ve söyler, açılamaz; önceden açıksa kapatılabilir", async () => {
    stubApi({ ...TENANT, [URL]: setting(false) })
    const { unmount } = await renderRoute(PAGE, user(false))
    expect(await screen.findByText(CLOSED)).toBeInTheDocument()
    expect(screen.getByRole("switch", TITLE)).toBeDisabled()
    unmount()
    stubApi({ ...TENANT, [URL]: setting(true) })
    await renderRoute(PAGE, user(false))
    expect(await screen.findByText(CLOSED)).toBeInTheDocument()
    expect(screen.getByRole("switch", TITLE)).toBeEnabled()
  })

  it("sunucu açmayı reddederse (409) neden formda yazar", async () => {
    let reply: unknown = setting(false)
    stubApi({ ...TENANT, [URL]: () => reply })
    await renderRoute(PAGE, user())
    const events = userEvent.setup()
    await events.click(await screen.findByRole("switch", TITLE))
    reply = apiError(409, "run_detail_disabled")
    await events.click(screen.getByRole("button", { name: "Kaydet" }))
    expect(await screen.findByRole("alert")).toHaveTextContent(CLOSED)
  })

  it("izinsiz: kurum ayarlarını yöneten kişide bile kart yok, istek atılmaz", async () => {
    const fetch = stubApi({ ...TENANT, [URL]: setting(true) })
    await renderRoute(PAGE, me(["platform.settings.manage"]))
    expect(await screen.findByRole("switch", { name: "Sohbette resim" })).toBeInTheDocument()
    expect(screen.queryByRole("region", TITLE)).toBeNull()
    expect(calls(fetch, URL)).toEqual([])
  })
})
