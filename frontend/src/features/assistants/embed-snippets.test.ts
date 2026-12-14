import { describe, expect, it } from "vitest"

import { embedSnippets } from "./embed-snippets"

const S = embedSnippets({
  sessionsUrl: "https://api.ornek.test/v1/embed/sessions",
  widgetUrl: "https://api.ornek.test/embed/v1/widget.js",
  modelName: "assistant:ik-asistani",
})

describe("embedSnippets", () => {
  it("sunucu örnekleri API anahtarını ortam değişkeninden okur, tarayıcıya koymaz", () => {
    for (const code of [S.curl, S.python, S.node]) {
      expect(code).toContain("FABREON_API_KEY")
      expect(code).not.toContain("HISAR_API_KEY")
      expect(code).toContain("assistant:ik-asistani")
      expect(code).toContain("https://api.ornek.test/v1/embed/sessions")
    }
    expect(S.page).not.toContain("FABREON_API_KEY")
    expect(S.iframe).not.toContain("FABREON_API_KEY")
    expect(S.page).not.toContain("HISAR_API_KEY")
    expect(S.iframe).not.toContain("HISAR_API_KEY")
  })

  it("sayfa örneği widget'ı yükler ve getToken ile belirteci kendi sunucusundan alır", () => {
    expect(S.page).toContain('<script src="https://api.ornek.test/embed/v1/widget.js"></script>')
    expect(S.page).toContain("Hisar.mount(")
    expect(S.page).toContain('fetch("/hisar-token")')
  })
})
