import { screen, within } from "@testing-library/react"
import { afterEach, describe, expect, it, vi } from "vitest"

import { me, renderRoute, stubApi } from "@/test/app-router"

afterEach(() => vi.unstubAllGlobals())

const KEYS = "platform.api_keys.view"
const ALL = "Her anahtar tüm hizmetlerde çalışır; hizmet başına ayrı anahtar gerekmez."

async function quickstart(perms: string[]) {
  stubApi({ "/api-keys": [] })
  await renderRoute("/api-keys", me(perms))
  const section = (await screen.findByRole("heading", { name: "Başlangıç kılavuzu" })).closest("section")
  if (!(section instanceof HTMLElement)) throw new Error("bölüm yok")
  return section
}

const hrefs = (section: HTMLElement) =>
  within(section)
    .queryAllByRole("link")
    .map((a) => a.getAttribute("href"))

describe("Başlangıç kılavuzu (AKB, tek başlangıç noktası)", () => {
  it("üç izinle: cümle, adres, üç yönlendirme; Asistanlar yerleşik asistanın model adını taşır", async () => {
    const section = await quickstart([
      KEYS,
      "platform.catalog.view",
      "studio.assistants.view",
      "knowledge.collections.manage",
    ])
    expect(within(section).getByText(ALL)).toBeInTheDocument()
    expect(section.querySelector('pre[aria-label="base_url"]')).not.toBeNull()
    expect(within(section).getByRole("heading", { name: "Nereden başlamalı?" })).toBeInTheDocument()
    expect(hrefs(section)).toEqual(["/models", "/assistants", "/collections"])
    const assistants = within(section).getByRole("link", { name: "Asistanlar" }).closest("li")
    if (!(assistants instanceof HTMLElement)) throw new Error("satır yok")
    expect(within(assistants).getByText("assistant:document-assistant")).toHaveAttribute("translate", "no")
  })

  it("yalnızca anahtarları görme izniyle cümle ve adres var, Nereden başlamalı? yok", async () => {
    const section = await quickstart([KEYS])
    expect(within(section).getByText(ALL)).toBeInTheDocument()
    expect(section.querySelector('pre[aria-label="base_url"]')).not.toBeNull()
    expect(within(section).queryByRole("heading", { name: "Nereden başlamalı?" })).toBeNull()
    expect(hrefs(section)).toEqual([])
  })

  it("koleksiyonları görüp yönetemeyen Koleksiyonlar yönlendirmesini görmez", async () => {
    // Sekme koşuluyla aynı izin: API sekmesi yalnızca knowledge.collections.manage sahibine görünür
    const section = await quickstart([KEYS, "platform.catalog.view", "knowledge.collections.view"])
    expect(hrefs(section)).toEqual(["/models"])
  })

  it("yalnızca koleksiyonları yönetebilen: yalnızca Koleksiyonlar", async () => {
    const section = await quickstart([KEYS, "knowledge.collections.manage"])
    expect(hrefs(section)).toEqual(["/collections"])
  })
})
