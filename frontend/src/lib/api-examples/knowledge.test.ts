import { describe, expect, it } from "vitest"

import { ragExamples, searchExample } from "./knowledge"

describe("RAG API örnekleri", () => {
  const ex = ragExamples("https://api.ornek.test/v1", "11111111-2222-3333-4444-555555555555")

  it("adres ve koleksiyon kimliği örnekte; anahtar koda gömülmez, ortamdan okunur", () => {
    for (const code of Object.values(ex)) {
      expect(code).toContain("https://api.ornek.test/v1/")
      expect(code).toContain("FABREON_API_KEY")
      expect(code).not.toContain("HISAR_API_KEY")
      expect(code).not.toMatch(/sk-[A-Za-z0-9]/)
    }
    expect(ex.search).toContain('"collection_ids": ["11111111-2222-3333-4444-555555555555"]')
    expect(ex.upload).toContain("collection_id=11111111-2222-3333-4444-555555555555")
  })

  it("docs/03'teki uçlar: liste, arama, yükleme (Idempotency-Key), durum", () => {
    expect(ex.list).toContain("/v1/collections")
    expect(ex.search).toContain("/v1/search")
    expect(ex.upload).toContain("/v1/documents ")
    expect(ex.upload).toContain("Idempotency-Key")
    expect(ex.status).toContain("/v1/documents/<document-id>")
  })

  it("arama örneği üç dilde: aynı uç, koleksiyon ve anahtar ortamdan; ek paket yok", () => {
    const s = searchExample("https://api.ornek.test/v1", "c-1")
    for (const code of Object.values(s)) {
      expect(code).toContain("https://api.ornek.test/v1/search")
      expect(code).toContain("c-1")
      expect(code).toContain("FABREON_API_KEY")
      expect(code).not.toContain("HISAR_API_KEY")
      expect(code).not.toMatch(/sk-[A-Za-z0-9]/)
    }
    expect(s.curl).toBe(ragExamples("https://api.ornek.test/v1", "c-1").search)
    expect(s.python.startsWith("import os\n")).toBe(true)
    expect(s.python).toContain("urllib.request")
    expect(s.python).not.toMatch(/httpx|requests/)
    expect(s.typescript).toContain("fetch(")
  })
})
