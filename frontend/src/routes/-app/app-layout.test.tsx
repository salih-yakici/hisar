import { screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it, vi } from "vitest"

import type { TaskApproval } from "@/features/tasks/api"
import { tenantMeKeys } from "@/lib/tenant-limits/api"
import { PENDING, apiError, me, renderRoute, stubApi } from "@/test/app-router"

/** Kabuk: kenar çubuğu, zil ve kullanıcı menüsü. İçerik olarak en hafif sayfa (yetkisiz ayarlar, veri istemez). */
const PAGE = "/settings"
const REVIEWER = me(["harness.tasks.create", "platform.approvals.review"])

const APPROVAL: TaskApproval = {
  action_id: "act1",
  arguments: {},
  connection: "CRM",
  expires_at: null,
  four_eyes: false,
  outcome_unknown_before: false,
  run_id: "run1",
  since: "2026-11-23T09:00:00Z",
  task_id: "task1",
  task_name: "Haftalık rapor",
  tool: "crm_update",
}

afterEach(() => vi.unstubAllGlobals())

describe("Uygulama kabuğu", () => {
  it("yükleniyor: kurum adı ve sayfa çizilir, bildirim sayısı yok", async () => {
    stubApi({ "/tasks/approvals": PENDING, "/tasks": PENDING, "/change-requests": PENDING })
    await renderRoute(PAGE, REVIEWER)
    expect(await screen.findByRole("heading", { level: 1, name: "Ayarlar" })).toBeInTheDocument()
    expect(screen.getByText("Örnek A.Ş.")).toBeInTheDocument()
    expect(screen.getByRole("button", { name: "Bildirimler" })).toBeInTheDocument()
    expect(screen.queryByLabelText(/bekleyen$/)).toBeNull()
  })

  it("boş: bekleyen yoksa zil bunu söyler, kenar çubuğunda sayaç yok", async () => {
    const user = userEvent.setup()
    stubApi({ "/tasks/approvals": [], "/tasks": [], "/change-requests": [] })
    await renderRoute(PAGE, REVIEWER)
    await user.click(await screen.findByRole("button", { name: "Bildirimler" }))
    expect(await screen.findByText(/Bekleyen bir şey yok/)).toBeInTheDocument()
    expect(screen.queryByLabelText(/\d+ bekleyen$/)).toBeNull()
  })

  it("hata: bildirim verisi okunamasa da kabuk ve sayfa çalışır", async () => {
    stubApi({
      "/tasks/approvals": apiError(403, "forbidden"),
      "/tasks": apiError(403, "forbidden"),
      "/change-requests": apiError(403, "forbidden"),
    })
    await renderRoute(PAGE, REVIEWER)
    expect(await screen.findByRole("heading", { level: 1, name: "Ayarlar" })).toBeInTheDocument()
    expect(screen.getByRole("button", { name: "Bildirimler" })).toBeInTheDocument()
  })

  it("dolu: onay bekleyen görev zilde ve Görevler sayacında", async () => {
    const user = userEvent.setup()
    stubApi({ "/tasks/approvals": [APPROVAL], "/tasks": [], "/change-requests": [] })
    await renderRoute(PAGE, REVIEWER)
    const bell = await screen.findByRole("button", { name: "Bildirimler: 1 bekleyen" })
    const badge = screen.getByLabelText("1 bekleyen")
    expect(within(badge.closest("li")!).getByRole("link", { name: "Görevler" })).toHaveAttribute("href", "/tasks")
    await user.click(bell)
    expect(await screen.findByText("Haftalık rapor")).toBeInTheDocument()
  })
})

describe("Uygulama kabuğu › Projeler girişi", () => {
  const MEMBER = me(["conversations.chat.use"])
  const PID = "3f1c2b4a-5d6e-4f70-8a91-b2c3d4e5f601"
  const tenant = (projects: number, general = true) => ({
    id: "t1",
    name: "Örnek A.Ş.",
    slug: "ornek",
    general_assistant: general,
    question_insights: false,
    limits: { projects_per_user: projects },
    timezone: "UTC",
  })
  const link = (name: string) => screen.findByRole("link", { name })

  it("sohbet izni, genel asistan ve sınır varken Sohbet'in hemen altında", async () => {
    stubApi({ "/tenants/me": tenant(20) })
    await renderRoute(PAGE, MEMBER)
    const projects = await link("Projeler")
    expect(projects).toHaveAttribute("href", "/projects")
    expect(projects).not.toHaveAttribute("aria-current")
    const row = projects.closest("li")
    expect(row?.previousElementSibling).toBe((await link("Sohbet")).closest("li"))
  })

  it.each(["/projects", `/projects/${PID}`, `/projects/${PID}?conversation=${PID}`])(
    "%s adresinde Projeler seçili, Sohbet değil",
    async (url) => {
      stubApi({ "/tenants/me": tenant(20) })
      await renderRoute(url, MEMBER)
      expect(await link("Projeler")).toHaveAttribute("aria-current", "page")
      expect(await link("Sohbet")).not.toHaveAttribute("aria-current")
    }
  )

  it.each([
    ["sınır 0", tenant(0), MEMBER],
    ["genel asistan kapalı", tenant(20, false), MEMBER],
    ["sohbet izni yok", tenant(20), REVIEWER],
    ["kurum okunamadı", apiError(500, "internal_error"), MEMBER],
  ])("%s: giriş yok", async (_, reply, user) => {
    stubApi({ "/tenants/me": reply })
    const { queryClient } = await renderRoute(PAGE, user)
    await screen.findByRole("heading", { level: 1, name: "Ayarlar" })
    await waitFor(() => expect(queryClient.isFetching({ queryKey: tenantMeKeys.me })).toBe(0))
    expect(screen.queryByRole("link", { name: "Projeler" })).toBeNull()
  })

  it("kurum yüklenmeden giriş yok (açılıp kaybolmaz)", async () => {
    stubApi({ "/tenants/me": PENDING })
    await renderRoute(PAGE, MEMBER)
    expect(await link("Sohbet")).toBeInTheDocument()
    expect(screen.queryByRole("link", { name: "Projeler" })).toBeNull()
  })
})

describe("Uygulama kabuğu › kurum logosu (IKK)", () => {
  const TENANT = { name: "Örnek A.Ş.", general_assistant: true, limits: {}, logo: "s1" }
  const brand = () => document.querySelector<HTMLElement>('[data-slot="sidebar-header"] a')

  it("logo varken önde logo ve kurum adı, altında Fabreon; adres logonun sürümünü taşır", async () => {
    stubApi({ "/tenants/me": TENANT })
    await renderRoute(PAGE, me(["conversations.chat.use"]))
    await waitFor(() => expect(brand()?.querySelector("img")).toHaveAttribute("src", "/api/tenants/me/logo.webp?v=s1"))
    expect(brand()).toHaveTextContent(/^Örnek A\.Ş\.Fabreon$/)
  })

  it.each([
    ["logo yok", { ...TENANT, logo: null }, me(["conversations.chat.use"])],
    ["sohbet izni olmayan rol logoyu okuyamaz", TENANT, REVIEWER],
  ])("%s: Fabreon işareti, altında kurum adı", async (_, tenant, user) => {
    stubApi({ "/tenants/me": tenant })
    const { queryClient } = await renderRoute(PAGE, user)
    await screen.findByRole("heading", { level: 1, name: "Ayarlar" })
    await waitFor(() => expect(queryClient.isFetching({ queryKey: tenantMeKeys.me })).toBe(0))
    expect(brand()?.querySelector("img")).toBeNull()
    expect(brand()).toHaveTextContent(/^FabreonÖrnek A\.Ş\.$/)
  })
})
