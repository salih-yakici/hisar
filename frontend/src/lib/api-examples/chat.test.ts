import { describe, expect, it } from "vitest"

import { ASSISTANT_MODEL, chatExample } from "@/lib/api-examples/chat"
import type { Snippets } from "@/lib/api-examples/snippet"
import type { SamplingParam } from "@/lib/models/sampling"

const BASE = "https://api.example.test/v1"

/** curl gövdesi: `-d '` ile son tek tırnak arası. */
const curlBody = (curl: string) => JSON.parse(curl.slice(curl.indexOf("-d '") + 4, curl.lastIndexOf("'")))

/** Her örnekte: adres, verilen ad, anahtar ortamdan (Fabreon adıyla), rol adı ve anahtar değeri yok. */
function expectSafe(ex: Snippets, model: string) {
  for (const code of Object.values(ex)) {
    expect(code).toContain(BASE)
    expect(code).toContain(model)
    expect(code).toContain("FABREON_API_KEY")
    expect(code).not.toContain("HISAR_API_KEY")
    expect(code).not.toMatch(/sk-[A-Za-z0-9]/)
    expect(code.toLowerCase()).not.toContain("sk-hisar")
    for (const role of ['"strong"', '"medium"', '"tts"', '"stt"']) expect(code).not.toContain(role)
  }
  expect(ex.python.startsWith("import os\n")).toBe(true)
}

describe("chatExample — Playground (asistan)", () => {
  it("asistan: model adı assistant:<slug>, sıcaklık ve sistem iletisi yok, kaynak notu var; gövde geçerli JSON", () => {
    const s = chatExample(BASE, { model: "assistant:ik", sources: true })
    expect(curlBody(s.curl).model).toBe("assistant:ik")
    expect(s.curl).not.toContain("temperature")
    expect(s.python).toContain('model="assistant:ik"')
    expect(s.python).toContain("model_extra")
    expect(s.typescript).toContain("metadata?.sources")
    // e2e sözleşmesi (playground.spec.ts): curl'de "model": "<ad>", Python'da model="<ad>"
    expect(s.curl).toContain('"model": "assistant:ik"')
    expectSafe(s, "assistant:ik")
  })
})

describe("chatExample — düz model ve yerleşik asistan", () => {
  const ex = chatExample(BASE, { model: "hisar-qwen3.8-27b" })
  const assistant = chatExample(BASE, { model: ASSISTANT_MODEL, message: "Yıllık izin kaç gün?", sources: true })

  it("adres ve sunucunun verdiği model adı her örnekte; anahtar koda gömülmez, ortamdan okunur", () => {
    expectSafe(ex, '"hisar-qwen3.8-27b"')
    expectSafe(assistant, '"assistant:document-assistant"')
  })

  it("asistan örneği aynı adresi ve sohbet ucunu kullanır", () => {
    expect(assistant.curl).toContain(`${BASE}/chat/completions`)
    expect(curlBody(assistant.curl)).toEqual({
      model: "assistant:document-assistant",
      messages: [{ role: "user", content: "Yıllık izin kaç gün?" }],
    })
  })

  it("basit hâlde örnekleme parametresi yok", () => {
    for (const code of Object.values(ex)) expect(code).not.toMatch(/top_p|top_k|extra_body|vllm/)
  })
})

describe("chatExample — gelişmiş parametrelerle", () => {
  const sampling: SamplingParam[] = [
    { name: "top_p", low: 0.05, high: 1, default: 0.95, integer: false },
    { name: "top_k", low: 1, high: 100, default: 20, integer: true },
    { name: "min_p", low: 0, high: 0.5, default: 0, integer: false },
    { name: "presence_penalty", low: 0, high: 2, default: 1.5, integer: false },
  ]
  const ex = chatExample(BASE, { model: "hisar-qwen4", sampling })

  it("curl gövdesinde önerilen değerler", () => {
    expect(curlBody(ex.curl)).toMatchObject({
      model: "hisar-qwen4",
      top_p: 0.95,
      top_k: 20,
      min_p: 0,
      presence_penalty: 1.5,
    })
    expectSafe(ex, "hisar-qwen4")
  })

  it("Python: OpenAI parametresi doğrudan argüman, ötekiler extra_body içinde", () => {
    expect(ex.python).toMatch(/^ {4}top_p=0\.95,$/m)
    expect(ex.python).toMatch(/^ {4}presence_penalty=1\.5,$/m)
    expect(ex.python).toContain('extra_body={"top_k": 20, "min_p": 0.0}')
    expect(ex.python).not.toMatch(/^ {4}top_k=/m)
  })

  it("TypeScript: OpenAI dışı adlar ayrı değişkende, çağrıda yayılır; bastırma satırı yok", () => {
    expect(ex.typescript).toContain("const vllm = { top_k: 20, min_p: 0 }")
    expect(ex.typescript).toContain("  ...vllm,")
    expect(ex.typescript).toContain("  top_p: 0.95,")
    expect(ex.typescript).not.toContain("@ts-expect-error")
    expect(ex.typescript).not.toMatch(/^ {2}top_k:/m)
  })
})
