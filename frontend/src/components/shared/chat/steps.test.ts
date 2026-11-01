import { describe, expect, it } from "vitest"

import type { ChatStepRef } from "@/lib/chat/types"
import { stepLabel } from "./steps"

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

  it("ad bilinmiyorsa eski etikete düşer", () => {
    expect(stepLabel(read({ document_id: "yok" }), names)).toBe("Bir dokümanın tamamını okudu")
    expect(stepLabel(read({ document_id: "d1" }))).toBe("Bir dokümanın tamamını okudu")
  })
})
