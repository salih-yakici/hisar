import { screen, within } from "@testing-library/react"
import { afterEach, describe, expect, it, vi } from "vitest"

import { me, renderRoute, stubApi } from "@/test/app-router"

afterEach(() => vi.unstubAllGlobals())

async function quickstart(perms: string[]) {
  stubApi({ "/api-keys": [] })
  await renderRoute("/api-keys", me(perms))
  const section = (await screen.findByRole("heading", { name: "Başlangıç kılavuzu" })).closest("section")
  if (!section) throw new Error("bölüm yok")
  return section
}

describe("Başlangıç kılavuzu (kısa, MH)", () => {
  it("adres ve Modeller bağlantısı", async () => {
    const section = await quickstart(["platform.api_keys.view", "platform.catalog.view"])
    expect(section.querySelector('pre[aria-label="base_url"]')).not.toBeNull()
    expect(within(section).getByRole("link", { name: "Modeller ve örnekler" })).toHaveAttribute("href", "/models")
  })

  it("modelleri görme izni yoksa bağlantı yok", async () => {
    const section = await quickstart(["platform.api_keys.view"])
    expect(section.querySelector('pre[aria-label="base_url"]')).not.toBeNull()
    expect(within(section).queryByRole("link")).toBeNull()
  })
})
