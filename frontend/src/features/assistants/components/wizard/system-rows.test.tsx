/** Yetenekler › Araçlar › Bağlı sistemler (ARC, Kabul 5): sistem ve sistem başına yazma seçimi, pasif sistem, hata. */
import { render, screen, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { useForm, useWatch } from "react-hook-form"
import { beforeEach, describe, expect, it, vi } from "vitest"

import type { ToolSource } from "@/features/assistants/components/wizard/tools-section"
import { ToolsSection } from "@/features/assistants/components/wizard/tools-section"
import type { WizardValues } from "@/features/assistants/schemas"
import { definitionOf, newAssistantValues } from "@/features/assistants/wizard-values"
import { ApiError } from "@/lib/api-error"
import type { McpConnection } from "@/lib/mcp-connections/types"

const system = (slug: string, name: string, more: Partial<McpConnection> = {}): McpConnection => ({
  id: slug,
  slug,
  name,
  url: `https://${slug}.example.test`,
  kind: "mcp",
  catalog_slug: null,
  hosting: "on-prem",
  identity_mode: "tenant",
  status: "approved",
  provision_status: "ready",
  enabled_tools: ["ara"],
  write_tools: [`${slug}_yaz`],
  created_at: "2026-12-20T09:00:00Z",
  review_note: null,
  reviewed_at: null,
  ...more,
})
const SYSTEMS = [system("erp", "ERP"), system("ik", "İK"), system("jira", "Jira")]
const query = vi.hoisted(() => ({ current: {} as object }))
vi.mock("@/features/assistants/hooks/use-assistants", () => ({
  useMcpConnections: () => query.current,
  useSkills: () => ({ data: [] }),
}))
vi.mock("@/lib/web-search/hooks", () => ({ useWebSearchSettings: () => ({ isSuccess: false, isError: false }) }))
vi.mock("@/lib/tenant-limits/hooks", () => ({ useTenantLimits: () => ({ presentations_allowed: true }) }))
vi.mock("@tanstack/react-router", () => ({ Link: () => null }))

const loaded = (data: McpConnection[]) => ({ isPending: false, isError: false, data })
beforeEach(() => {
  query.current = loaded(SYSTEMS)
})

function Harness({ initial, source }: { initial: Partial<WizardValues>; source?: ToolSource }) {
  const form = useForm<WizardValues>({ defaultValues: { ...newAssistantValues(), ...initial } })
  const v = useWatch({ control: form.control, compute: (x) => x })
  const shown = [v.mcp, v.mcp_write, v.mcp_write_connections, v.api_write, v.api_auto_tools]
  return (
    <>
      <ToolsSection form={form} toolSource={source} />
      <output data-saved={definitionOf(v, null).api_auto_tools?.join()}>{JSON.stringify(shown)}</output>
    </>
  )
}
const open = (initial: Partial<WizardValues> = {}, source?: ToolSource) => {
  render(<Harness initial={initial} source={source} />)
  return userEvent.setup()
}
const values = () => JSON.parse(screen.getByRole("status").textContent ?? "null") as unknown
const toggle = (name: string) => screen.getByRole("switch", { name })
const write = (name: string) => screen.queryByRole("switch", { name: `${name}: yazma işlemlerine izin ver` })

describe("bağlı sistemler", () => {
  it("yeni asistan: seçilen sistem okur, yazma kapalı gelir ve ayrıca açılır", async () => {
    const user = open()
    expect(write("Jira")).toBeNull()
    await user.click(toggle("Jira"))
    expect(write("Jira")).not.toBeChecked()
    expect(values()).toEqual([["jira"], false, [], "off", []])
    expect(screen.queryByRole("radiogroup", { name: "API'de yazma" })).toBeNull()
    await user.click(toggle("Jira: yazma işlemlerine izin ver"))
    expect(values()).toEqual([["jira"], true, ["jira"], "off", []])
    expect(screen.getByRole("radiogroup", { name: "API'de yazma" })).toBeInTheDocument()
    // Klavye sırası: önce sistemin anahtarı, sonra onun yazma izni
    toggle("Jira").focus()
    await user.tab()
    expect(write("Jira")).toHaveFocus()
  })

  it("eski asistan: hepsi açık görünür; sistem eklenince eskiler açık kalır, yeni kapalı (A-T8)", async () => {
    const user = open({ mcp: ["erp", "jira"], mcp_write: true, mcp_write_connections: null })
    expect(write("ERP")).toBeChecked()
    expect(write("Jira")).toBeChecked()
    await user.click(toggle("İK"))
    expect(write("İK")).not.toBeChecked()
    expect(values()).toEqual([["erp", "jira", "ik"], true, ["erp", "jira"], "off", []])
  })

  it("yazması kapanan sistemin aracı otomatik listeden düşer (A-K7)", async () => {
    const user = open({
      mcp: ["erp", "jira"],
      mcp_write: true,
      mcp_write_connections: null,
      api_write: "auto",
      api_auto_tools: ["erp_yaz", "jira_yaz"],
    })
    await user.click(toggle("ERP: yazma işlemlerine izin ver"))
    expect(values()).toEqual([["erp", "jira"], true, ["jira"], "auto", ["jira_yaz"]])
    expect(screen.queryByRole("checkbox", { name: "erp_yaz" })).toBeNull()
  })

  it("otomatik listede artık açık olmayan ad işaretli görünür; kaldırılınca ötekiler korunarak kaydedilir", async () => {
    const saved = { mcp: ["erp", "jira"], mcp_write: true, mcp_write_connections: null, api_write: "auto" as const }
    const user = open({ ...saved, api_auto_tools: ["erp_eski", "jira_yaz"] })
    const stale = screen.getByRole("checkbox", { name: "erp_eski Artık açık değil" })
    expect(stale).toBeChecked()
    expect(screen.getByRole("checkbox", { name: "jira_yaz" })).toBeChecked()
    expect(values()).toEqual([["erp", "jira"], true, null, "auto", ["erp_eski", "jira_yaz"]]) // sessizce silinmez
    await user.click(stale)
    expect(screen.queryByRole("checkbox", { name: /erp_eski/ })).toBeNull()
    expect(values()).toEqual([["erp", "jira"], true, null, "auto", ["jira_yaz"]])
    expect(screen.getByRole("status")).toHaveAttribute("data-saved", "jira_yaz")
  })

  it("açık yazma aracı hiç kalmasa da eski ad görünür ve kip değiştirilebilir", async () => {
    query.current = loaded([system("erp", "ERP", { write_tools: [] })])
    const user = open({
      mcp: ["erp"],
      mcp_write: true,
      mcp_write_connections: ["erp"],
      api_write: "auto",
      api_auto_tools: ["erp_eski"],
    })
    await user.click(screen.getByRole("checkbox", { name: "erp_eski Artık açık değil" }))
    await user.click(screen.getByRole("radio", { name: /^Onaylı/ }))
    expect(values()).toEqual([["erp"], true, ["erp"], "approve", []])
  })

  it("bağlantılar yüklenmeden hiçbir ad 'artık açık değil' sayılmaz", () => {
    query.current = { isPending: true, isError: false, data: undefined }
    open({ mcp: ["erp"], mcp_write: true, api_write: "auto", api_auto_tools: ["erp_yaz"] })
    expect(screen.queryByText("Artık açık değil")).toBeNull()
  })

  it("seçilemeyen sistem nedeniyle pasif; reddedilen görünmez, seçili kalmışsa kapatılabilir", async () => {
    query.current = loaded([
      system("a", "Bekleyen", { status: "pending" }),
      system("b", "Uçsuz", { enabled_tools: [], write_tools: [] }),
      system("c", "Reddedilen", { status: "rejected" }),
      system("d", "Eski", { status: "rejected" }),
    ])
    const user = open({ mcp: ["d"] })
    expect(toggle("Bekleyen")).toBeDisabled()
    expect(screen.getByText("Onay bekliyor")).toBeInTheDocument()
    expect(toggle("Uçsuz")).toBeDisabled()
    expect(screen.getByText("Açık işlem yok")).toBeInTheDocument()
    expect(screen.queryByRole("switch", { name: "Reddedilen" })).toBeNull()
    await user.click(toggle("Eski"))
    expect(values()).toEqual([[], false, [], "off", []])
  })

  it("işlem adıyla arama; sağlık rozeti rotadan gelir", async () => {
    const user = open({}, { health: (c) => c.slug === "erp" && "ulaşılamıyor" })
    expect(screen.getByText("ulaşılamıyor")).toBeInTheDocument()
    await user.type(screen.getByRole("searchbox", { name: "Araçlarda ara" }), "jira_yaz")
    const rows = within(screen.getByRole("group", { name: "Bağlı sistemler" })).getAllByRole("switch")
    expect(rows).toHaveLength(1)
    expect(screen.queryByRole("group", { name: "Yerleşik" })).toBeNull()
  })
})

describe("yükleniyor, boş, hata ve yeni araç", () => {
  it("yükleniyor: yerleşikler kullanılabilir", () => {
    query.current = { isPending: true, isError: false, data: undefined }
    open()
    expect(screen.queryByText(/Bağlı sistem/)).toHaveTextContent("Bağlı sistemler")
    expect(toggle("Hesapla")).toBeEnabled()
  })

  it("boş: bağlayabilene yolu, bağlayamayana kimin bağlayacağı", async () => {
    query.current = loaded([])
    const onAdd = vi.fn()
    const user = open({}, { onAdd })
    expect(screen.getByText(/“Yeni araç bağla” ile/)).toBeInTheDocument()
    await user.click(screen.getByRole("button", { name: "Yeni araç bağla" }))
    expect(onAdd).toHaveBeenCalledOnce()
  })

  it("izni olmayan: düğme yok", () => {
    query.current = loaded([])
    open()
    expect(screen.queryByRole("button", { name: "Yeni araç bağla" })).toBeNull()
    expect(screen.getByText(/Kurum yöneticisi Araçlar sayfasından/)).toBeInTheDocument()
  })

  it("sorgu hatasında boş metni değil hata görünür (hata ≠ boş); tekrar denenir", async () => {
    const refetch = vi.fn()
    const error = new ApiError(403, "forbidden", null)
    query.current = { isPending: false, isError: true, error, data: undefined, refetch }
    const user = open()
    expect(screen.getByRole("alert")).toHaveTextContent("Bu işlem için yetkin yok")
    expect(screen.queryByText(/Bağlı sistem yok/)).toBeNull()
    await user.click(screen.getByRole("button", { name: "Tekrar dene" }))
    expect(refetch).toHaveBeenCalledOnce()
  })
})
