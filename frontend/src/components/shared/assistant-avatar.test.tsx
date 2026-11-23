import { render, screen } from "@testing-library/react"
import { describe, expect, it } from "vitest"

import presets from "@/lib/avatar-presets.json"

import { AssistantAvatar, defaultAvatar, ICONS, PRESET_AVATARS, TONES } from "./assistant-avatar"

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
    expect(defaultAvatar("ik-asistani")).toBe(defaultAvatar("ik-asistani"))
    expect(defaultAvatar("general-assistant")).toBe("spark-navy")
    // Sunucu (gömülü pencere) aynı değerleri seçer: tests/portal_api/api/test_avatars_api.py
    expect(["ik-politika-asistani", "sözleşme-ğüş", "hukuk"].map(defaultAvatar)).toEqual([
      "spark-purple",
      "atom-teal",
      "atom-graphite",
    ])
  })

  it("erişilebilir ad 'yapay zekâ asistanı'; yüklenen görsel sürümlü adresle", () => {
    const { container, rerender } = render(<AssistantAvatar avatar="preset:brain-purple" seed="x" name="İK" />)
    expect(screen.getByRole("img", { name: "İK (yapay zekâ asistanı)" })).toBeInTheDocument()
    rerender(<AssistantAvatar avatar="upload:abc123" seed="x" name="İK" assistantId="a1" />)
    expect(container.querySelector("img")?.getAttribute("src")).toBe("/api/assistants/a1/avatar.webp?v=abc123")
    expect(screen.getByRole("img", { name: "İK (yapay zekâ asistanı)" })).not.toHaveTextContent("YZ")
  })

  it("simge ve ton sözlükleri avatar-presets.json ile birebir aynı", () => {
    expect(new Set(Object.keys(ICONS))).toEqual(new Set(presets.icons))
    expect(new Set(Object.keys(TONES))).toEqual(new Set(presets.tones))
  })

  it("her hazır avatar ayrı çizilir (simge × ton)", () => {
    const looks = PRESET_AVATARS.map((preset) => look(`preset:${preset}`))
    expect(new Set(looks).size).toBe(PRESET_AVATARS.length)
  })

  it("alan dışı preset varsayılan avatara düşer", () => {
    expect(look("preset:kivilcim-lacivert", "hukuk")).toBe(look(null, "hukuk"))
    expect(look("preset:yok", "hukuk")).toBe(look(`preset:${defaultAvatar("hukuk")}`, "hukuk"))
  })
})
