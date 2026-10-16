import { describe, expect, it } from "vitest"

import { playgroundSnippets } from "@/lib/playground-snippets"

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
