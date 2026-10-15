import { describe, expect, it } from "vitest"

import { playgroundSnippets } from "@/lib/playground-snippets"

const BASE = "https://api.example.test/v1"

describe("playgroundSnippets", () => {
  it("asistan: model adı assistant:<slug>, sıcaklık ve sistem iletisi yok, kaynak notu var", () => {
    const s = playgroundSnippets(BASE, { kind: "assistant", modelName: "assistant:ik" })
    expect(JSON.parse(s.curl.slice(s.curl.indexOf("-d '") + 4, -1)).model).toBe("assistant:ik")
    expect(s.curl).not.toContain("temperature")
    expect(s.python).toContain('model="assistant:ik"')
    expect(s.python).toContain("model_extra")
    expect(s.typescript).toContain("metadata?.sources")
  })

  it("model: sistem iletisi ve sıcaklık örneğe girer", () => {
    const s = playgroundSnippets(BASE, {
      kind: "model",
      model: "hisar-qwen2.5-7b",
      temperature: 0.7,
      systemPrompt: " Kısa yaz. ",
    })
    const body = JSON.parse(s.curl.slice(s.curl.indexOf("-d '") + 4, -1))
    expect(body).toEqual({
      model: "hisar-qwen2.5-7b",
      messages: [
        { role: "system", content: "Kısa yaz." },
        { role: "user", content: "Merhaba" },
      ],
      temperature: 0.7,
    })
    expect(s.python).toContain("temperature=0.7,")
    expect(s.typescript).toContain('{ role: "system", content: "Kısa yaz." }')
  })

  it("boş talimat sistem iletisi üretmez", () => {
    const s = playgroundSnippets(BASE, {
      kind: "model",
      model: "hisar-qwen2.5-14b",
      temperature: 0.2,
      systemPrompt: "   ",
    })
    expect(s.curl).not.toContain('"system"')
  })

  it("tırnak ve satır sonu kaçışlı: kabuk tek tırnağı kırılmaz, Python/TS dizgesi geçerli", () => {
    const prompt = `Müşteri'ye "nazik" ol\nve kısa yaz`
    const s = playgroundSnippets(BASE, {
      kind: "model",
      model: "hisar-qwen2.5-14b",
      temperature: 0,
      systemPrompt: prompt,
    })
    expect(s.curl).toContain(`Müşteri'\\''ye`)
    expect(s.curl.match(/^ {2}-d '/m)).not.toBeNull()
    expect(s.python).toContain(JSON.stringify(prompt))
    expect(s.typescript).toContain(JSON.stringify(prompt))
  })
})
