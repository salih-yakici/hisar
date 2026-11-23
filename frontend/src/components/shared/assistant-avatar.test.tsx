import { render, screen } from "@testing-library/react"
import { describe, expect, it } from "vitest"

import { AssistantAvatar, PRESET_AVATARS } from "./assistant-avatar"

/** Çizilen yüzün görünümü: simge sınıfı + ton geçişi (degrade sınıfları). */
function look(avatar: string | null, seed = "x"): string {
  const { container, unmount } = render(<AssistantAvatar avatar={avatar} seed={seed} name="A" />)
  const face = container.querySelector("[aria-hidden]") as HTMLElement
  const result = `${face.querySelector("svg")?.getAttribute("class")}|${face.className}`
  unmount()
  return result
}

describe("asistan avatarı (ADR-039)", () => {
  it("40 hazır avatar; varsayılan addan sabit, yerleşikler sabit", () => {
    expect(PRESET_AVATARS).toHaveLength(40)
    expect(new Set(PRESET_AVATARS).size).toBe(40)
    expect(look(null, "ik-asistani")).toBe(look(null, "ik-asistani"))
    expect(look(null, "general-assistant")).toBe(look("preset:spark-navy"))
    // Sunucu (gömülü pencere) aynı değerleri seçer: tests/portal_api/api/test_avatars_api.py
    expect(look(null, "ik-politika-asistani")).toBe(look("preset:spark-purple"))
    expect(look(null, "sözleşme-ğüş")).toBe(look("preset:atom-teal"))
    expect(look(null, "hukuk")).toBe(look("preset:atom-graphite"))
  })

  it("erişilebilir ad 'yapay zekâ asistanı'; yüklenen görsel sürümlü adresle", () => {
    const { container, rerender } = render(<AssistantAvatar avatar="preset:brain-purple" seed="x" name="İK" />)
    expect(screen.getByRole("img", { name: "İK (yapay zekâ asistanı)" })).toBeInTheDocument()
    rerender(<AssistantAvatar avatar="upload:abc123" seed="x" name="İK" assistantId="a1" />)
    expect(container.querySelector("img")?.getAttribute("src")).toBe("/api/assistants/a1/avatar.webp?v=abc123")
    expect(screen.getByRole("img", { name: "İK (yapay zekâ asistanı)" })).not.toHaveTextContent("YZ")
  })

  it("avatar-presets.json'daki her simge × ton ayrı çizilir (simge ve ton sözlüğü her birini karşılar)", () => {
    const looks = PRESET_AVATARS.map((preset) => look(`preset:${preset}`))
    expect(looks.every((x) => !x.startsWith("undefined|") && x.includes("from-(--avatar-"))).toBe(true)
    expect(new Set(looks).size).toBe(PRESET_AVATARS.length)
  })

  it("alan dışı preset varsayılan avatara düşer", () => {
    expect(look("preset:kivilcim-lacivert", "hukuk")).toBe(look(null, "hukuk"))
    expect(look("preset:yok", "hukuk")).toBe(look("preset:atom-graphite", "hukuk"))
  })
})
