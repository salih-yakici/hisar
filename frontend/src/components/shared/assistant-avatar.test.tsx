import { render, screen } from "@testing-library/react"
import { describe, expect, it } from "vitest"

import { AssistantAvatar, defaultAvatar, PRESET_AVATARS } from "./assistant-avatar"

describe("asistan avatarı (ADR-039)", () => {
  it("40 hazır avatar; varsayılan addan sabit, yerleşikler sabit", () => {
    expect(PRESET_AVATARS).toHaveLength(40)
    expect(new Set(PRESET_AVATARS).size).toBe(40)
    expect(defaultAvatar("ik-asistani")).toBe(defaultAvatar("ik-asistani"))
    expect(defaultAvatar("genel-asistan")).toBe("kivilcim-lacivert")
    // Sunucu (gömülü pencere) aynı değerleri seçer: tests/portal_api/api/test_avatars_api.py
    expect(["ik-politika-asistani", "sözleşme-ğüş", "hukuk"].map(defaultAvatar)).toEqual([
      "kivilcim-mor",
      "atom-turkuaz",
      "atom-grafit",
    ])
  })

  it("erişilebilir ad 'yapay zekâ asistanı'; yüklenen görsel sürümlü adresle", () => {
    const { container, rerender } = render(<AssistantAvatar avatar="preset:beyin-mor" seed="x" name="İK" />)
    expect(screen.getByRole("img", { name: "İK (yapay zekâ asistanı)" })).toBeInTheDocument()
    rerender(<AssistantAvatar avatar="upload:abc123" seed="x" name="İK" assistantId="a1" />)
    expect(container.querySelector("img")?.getAttribute("src")).toBe("/api/assistants/a1/avatar.webp?v=abc123")
    expect(screen.getByRole("img", { name: "İK (yapay zekâ asistanı)" })).not.toHaveTextContent("YZ")
  })
})
