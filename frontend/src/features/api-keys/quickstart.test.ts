import { describe, expect, it } from "vitest"

import { quickstartExamples } from "./quickstart"

describe("başlangıç örnekleri", () => {
  const ex = quickstartExamples("https://api.ornek.test/v1")

  it("adres ve takma ad her örnekte; anahtar koda gömülmez, ortamdan okunur", () => {
    for (const code of Object.values(ex)) {
      expect(code).toContain("https://api.ornek.test/v1")
      expect(code).toMatch(/"strong"|"assistant:dokuman-asistani"/)
      expect(code).toContain("HISAR_API_KEY")
      expect(code).not.toMatch(/sk-[A-Za-z0-9]/)
    }
  })

  it("asistan örneği aynı adresi ve sohbet ucunu kullanır", () => {
    expect(ex.assistant).toContain("https://api.ornek.test/v1/chat/completions")
    expect(ex.assistant).toContain('"assistant:dokuman-asistani"')
  })

  it("Python örneği kendi başına çalışır (os içe aktarılır)", () => {
    expect(ex.python.startsWith("import os\n")).toBe(true)
  })
})
