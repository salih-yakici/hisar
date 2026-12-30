import { describe, expect, it } from "vitest"

import type { ChatStepRef } from "@/lib/chat/types"
import { planItems } from "./plan-card"
import { stepLabel } from "./step-labels"

const read = (args: Record<string, unknown>) => ({ tool: "get_document", ok: true, arguments: args }) as ChatStepRef

describe("stepLabel", () => {
  const names = new Map([["d1", "izin-politikasi.pdf"]])

  it("okunan dokümanın adını yazar; iki okuma ayırt edilir", () => {
    expect(stepLabel(read({ document_id: "d1" }), names)).toBe("“izin-politikasi.pdf” dokümanını okudu")
    expect(stepLabel(read({ document_id: "d1", page_from: 3, page_to: 7 }), names)).toBe(
      "“izin-politikasi.pdf” dokümanını okudu (s. 3–7)"
    )
  })

  it("bellek adımları kullanıcıya not metniyle görünür", () => {
    const step = (tool: string, note?: string) => ({ tool, ok: true, arguments: note ? { note } : {} }) as ChatStepRef
    expect(stepLabel(step("remember_user", "Rapor kısa"))).toBe("Belleğine not aldı: “Rapor kısa”")
    expect(stepLabel(step("propose_memory", "VPN açık"))).toBe("Asistan belleğine not aldı: “VPN açık”")
    expect(stepLabel(step("memory"))).toBe("Belleğe not için onay istedi")
  })

  it("saat aracı okunur etiketle görünür, ham ad görünmez", () => {
    const label = stepLabel({ tool: "current_time", ok: true, arguments: {} } as ChatStepRef)
    expect(label).toBe("Saate baktı")
    expect(label).not.toContain("current_time")
  })

  it("web araması sorgusuyla okunur etiket; ham ad görünmez (WA)", () => {
    const args: Record<string, unknown> = { query: "KVKK md. 9" }
    const label = stepLabel({ tool: "web_search", ok: true, arguments: args } as ChatStepRef)
    expect(label).toBe("İnternette aradı: “KVKK md. 9”")
    expect(label).not.toContain("web_search")
  })

  it("sunum adımı başlıkla okunur etiket; ham ad ve yapı görünmez (SM)", () => {
    const step = (args: Record<string, unknown>) =>
      ({ tool: "create_presentation", ok: true, arguments: args }) as ChatStepRef
    expect(stepLabel(step({ title: "Bölge satışları" }))).toBe("Sunum hazırladı: “Bölge satışları”")
    expect(stepLabel(step({ deck: { title: "Q3" } }))).toBe("Sunum hazırladı: “Q3”")
    expect(stepLabel(step({ slides: [] }))).toBe("Sunum hazırladı")
  })

  it("ad bilinmiyorsa eski etikete düşer", () => {
    expect(stepLabel(read({ document_id: "yok" }), names)).toBe("Bir dokümanın tamamını okudu")
    expect(stepLabel(read({ document_id: "d1" }))).toBe("Bir dokümanın tamamını okudu")
  })
})

describe("planItems", () => {
  it("bilinmeyen JSON'dan plan: dizi değilse null, biçimsiz madde atlanır", () => {
    expect(planItems(undefined)).toBeNull()
    expect(planItems({ content: "x" })).toBeNull()
    expect(
      planItems([
        { content: "Ara", status: "completed" },
        { content: "Yaz", status: "bitti" },
        { status: "pending" },
        "metin",
        { content: "Gönder", status: "pending" },
      ])
    ).toEqual([
      { content: "Ara", status: "completed" },
      { content: "Gönder", status: "pending" },
    ])
  })
})
