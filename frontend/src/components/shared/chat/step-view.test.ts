/** Sohbetteki adım satırı (KAY): ne yaptı satırda, sonuç tıklayınca; arama metni ve toplu cevap gösterilmez. */
import { afterEach, describe, expect, it } from "vitest"

import { setToolLabels } from "@/lib/tool-labels"
import { chatStep } from "@/test/fixtures/chat"
import { chatStepView } from "./step-view"

afterEach(() => setToolLabels(null))

describe("chatStepView", () => {
  it("kod: dil ve sonuç, komut satırda, çıktı tıklayınca", () => {
    const step = chatStep({
      tool: "run_code",
      arguments: { language: "python", code: "print(42)" },
      output: "42\n",
      duration_ms: 3400,
    })
    expect(chatStepView(step)).toEqual({
      title: "Kod çalıştırdı",
      detail: "Python · başarılı",
      what: { text: "print(42)", code: true },
      result: { label: "Sonuç", text: "42" },
      ms: 3400,
    })
  })

  it("web araması: ne arandığı ve sayı; bulunanlar yok, çıktı gelse de", () => {
    const view = chatStepView(chatStep({ tool: "web_search", arguments: { query: "KVKK" }, count: 8, output: "sayfa" }))
    expect(view).toMatchObject({ title: "Web'de aradı", detail: "8 kayıt", what: { text: "KVKK" } })
    expect(view.result).toBeUndefined()
  })

  it("doküman araması: Bulunanlar yalnız adlar; doküman metni yok", () => {
    const view = chatStepView(
      chatStep({
        tool: "search_documents",
        arguments: { query: "izin" },
        count: 2,
        output: "gizli metin",
        found_titles: ["izin.pdf › Süreler", "ek.docx"],
      })
    )
    expect(view.result).toEqual({ label: "Bulunanlar", text: "izin.pdf › Süreler\nek.docx" })
  })

  it("alt görev: işi ve iç adımları; toplu cevabı yok", () => {
    const view = chatStepView(
      chatStep({
        tool: "sub_task:arastir",
        arguments: { task: "Fiyatları özetle" },
        output: "toplu cevap",
        steps: [chatStep({ tool: "calculate", arguments: { expression: "2+2" }, output: "4" })],
      })
    )
    expect(view).toMatchObject({
      title: "Alt görev açtı",
      detail: "arastir · 1 adım",
      what: { text: "Fiyatları özetle" },
    })
    expect(view.result).toBeUndefined()
    expect(view.steps?.[0]).toMatchObject({ title: "Hesap yaptı", what: { text: "2+2" }, result: { text: "4" } })
  })

  it("bağlı sistem: katalogdaki ad, gönderilen bilgi, sonuç ve hata nedeni", () => {
    setToolLabels({
      cards: {
        jira: {
          tools: { create: { done: { tr: "Jira'da kayıt oluşturdu" }, act: { tr: "Jira'da kayıt oluştur" } } },
          fields: {},
        },
      },
      fields: {},
      technical: [],
    })
    const base = { tool: "mcp:Jira/create", catalog: "jira", arguments: { proje: "SATIS", acil: true } }
    expect(chatStepView(chatStep({ ...base, output: "SATIS-418" }))).toMatchObject({
      title: "Jira'da kayıt oluşturdu",
      what: { text: "proje: SATIS\nacil: true", code: true },
      result: { label: "Sonuç", text: "SATIS-418" },
    })
    expect(chatStepView(chatStep({ ...base, pending: true })).title).toBe("Onayını istedi: Jira'da kayıt oluştur")
    expect(chatStepView(chatStep({ ...base, dry_run: true })).detail).toContain("KURU")
    const failed = chatStepView(chatStep({ ...base, ok: false, error: "tool_error", message: "alan zorunlu" }))
    expect(failed).toMatchObject({ detail: "Jira › create · sistem hata döndü · “alan zorunlu”", tone: "danger" })
  })

  it("tarayıcı sayfasının metni gösterilmez; adresi satırda", () => {
    const view = chatStepView(
      chatStep({ tool: "mcp:Web tarayıcısı/browser_navigate", arguments: { url: "https://a.test" }, output: "sayfa" })
    )
    expect(view.what?.text).toBe("url: https://a.test")
    expect(view.result).toBeUndefined()
  })

  it("kurumun kendi bağlı sistemindeki browser_ adlı aracın sonucu görünür (sunucu da saklar)", () => {
    const own = chatStep({ tool: "mcp:Envanter/browser_versions", arguments: {}, output: "Firefox 140" })
    expect(chatStepView(own).result).toEqual({ label: "Sonuç", text: "Firefox 140" })
  })

  it("boş sonuç, vazgeçme, saklanırken girdisi düşen ve eski argüman adlı adım", () => {
    expect(chatStepView(chatStep({ tool: "search_documents", empty: true, count: 0 })).detail).toBe("sonuç boş")
    const rejected = chatStepView(chatStep({ tool: "mcp:Jira/create", ok: false, error: "rejected" }))
    expect(rejected).toMatchObject({ title: "Yazma işlemi yapılmadı", detail: "Jira › create · kullanıcı vazgeçti" })
    expect(rejected.tone).toBeUndefined()
    const declined = (tool: string) => chatStepView(chatStep({ tool, ok: false, error: "rejected" }))
    expect(declined("mcp:Plan/write_todos")).toMatchObject({ title: "Plan onayı", detail: "kullanıcı vazgeçti" })
    for (const tool of ["mcp:Belleğim/remember_user", "mcp:Asistan belleği/propose_memory"])
      expect(declined(tool)).toMatchObject({ title: "Bellek notu onayı", detail: "kullanıcı vazgeçti" })
    expect(chatStepView(chatStep({ tool: "run_code" })).what).toBeUndefined()
    expect(chatStepView(chatStep({ tool: "run_code", arguments: { kod: "x=1" } }))).toMatchObject({
      title: "Kod çalıştırdı",
      what: { text: "x=1" },
    })
  })

  it("okunan doküman adıyla, netleştirme sorularıyla", () => {
    const names = new Map([["d1", "izin.pdf"]])
    const read = chatStepView(chatStep({ tool: "get_document", arguments: { document_id: "d1" } }), names)
    expect(read.what?.text).toBe("izin.pdf")
    const asked = chatStep({ tool: "clarify", arguments: { questions: [{ question: "Hangi yıl?", default: "2026" }] } })
    expect(chatStepView(asked).what?.text).toBe("Hangi yıl?")
  })
})
