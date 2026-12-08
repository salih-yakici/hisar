import { describe, expect, it } from "vitest"

import { embeddingExample, embeddingSamples } from "./embedding"
import { KEY_ENV } from "./snippet"

const BASE = "https://api.ornek.test/v1"
/** curl gövdesi: kabuk kaçışı ('\\'') geri alınır. */
const body = (curl: string) =>
  JSON.parse(curl.slice(curl.indexOf("-d '") + 4, curl.lastIndexOf("'")).replaceAll("'\\''", "'"))

describe("embeddingExample", () => {
  it("basit hâl tek metin, gelişmiş hâl toplu metin; ad ve adres her dilde, anahtar ortamdan", () => {
    const samples = embeddingSamples()
    const one = embeddingExample(BASE, "hisar-bge-m3", samples.slice(0, 1))
    const many = embeddingExample(BASE, "hisar-bge-m3", samples)
    expect(typeof body(one.curl).input).toBe("string")
    expect(Array.isArray(body(many.curl).input)).toBe(true)
    expect(body(many.curl).model).toBe("hisar-bge-m3")
    // Verilen metinler aynen gövdeye girer
    expect(body(one.curl).input).toBe(samples[0])
    expect(body(many.curl).input).toEqual(samples)
    for (const code of [...Object.values(one), ...Object.values(many)]) {
      expect(code).toContain(`${BASE}`)
      expect(code).toContain('"hisar-bge-m3"')
      expect(code).toContain("FABREON_API_KEY")
      expect(code).not.toContain("HISAR_API_KEY")
      expect(code).not.toMatch(/sk-[A-Za-z0-9]/)
      expect(code).not.toContain('"embedding"')
    }
    expect(one.python.startsWith("import os\n")).toBe(true)
    expect(many.python).toContain("for v in yanit.data:")
  })
})

describe("ortak sabitler (K5)", () => {
  it("ortam değişkeni Fabreon adıyla", () => {
    expect(KEY_ENV).toBe("FABREON_API_KEY")
  })
})
