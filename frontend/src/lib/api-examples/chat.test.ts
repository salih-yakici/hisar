import { describe, expect, it } from "vitest"

import { playgroundSnippets, quickstartExamples } from "@/lib/api-examples/chat"

const BASE = "https://api.example.test/v1"

describe("playgroundSnippets", () => {
  it("asistan: model adı assistant:<slug>, sıcaklık ve sistem iletisi yok, kaynak notu var; gövde geçerli JSON", () => {
    const s = playgroundSnippets(BASE, { kind: "assistant", modelName: "assistant:ik" })
    expect(JSON.parse(s.curl.slice(s.curl.indexOf("-d '") + 4, -1)).model).toBe("assistant:ik")
    expect(s.curl).not.toContain("temperature")
    expect(s.python).toContain('model="assistant:ik"')
    expect(s.python).toContain("model_extra")
    expect(s.typescript).toContain("metadata?.sources")
  })
})

describe("başlangıç örnekleri", () => {
  const ex = quickstartExamples("https://api.ornek.test/v1", "hisar-qwen3.8-27b")

  it("adres ve sunucunun verdiği model adı her örnekte; anahtar koda gömülmez, ortamdan okunur", () => {
    for (const code of Object.values(ex)) {
      expect(code).toContain("https://api.ornek.test/v1")
      expect(code).toMatch(/"hisar-qwen3\.8-27b"|"assistant:document-assistant"/)
      expect(code).not.toContain('"strong"')
      expect(code).toContain("HISAR_API_KEY")
      expect(code).not.toMatch(/sk-[A-Za-z0-9]/)
    }
  })

  it("asistan örneği aynı adresi ve sohbet ucunu kullanır", () => {
    expect(ex.assistant).toContain("https://api.ornek.test/v1/chat/completions")
    expect(ex.assistant).toContain('"assistant:document-assistant"')
  })

  it("Python örneği kendi başına çalışır (os içe aktarılır)", () => {
    expect(ex.python.startsWith("import os\n")).toBe(true)
  })
})
