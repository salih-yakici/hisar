import { describe, expect, it, vi } from "vitest"

import { TENANT_LIMITS_DEFAULT } from "@/lib/tenant-limits/defaults"
import { missingFiles, pathFor, placeFile, readText, rejectTotal, rejectUnread } from "./files"
import { bytesOf, skillSchemaFor } from "./schemas"

const none = new Set<string>()
const path = (name: string, taken = none) => pathFor(name, taken)

describe("dosya adından yol (DYS)", () => {
  it("betik scripts/, öteki references/; geçersiz karakter tire, uzantı küçük harf", () => {
    expect(path("teklif.py")).toBe("scripts/teklif.py")
    expect(path("RUN.PY")).toBe("scripts/RUN.py")
    expect(path("sorgu.sql")).toBe("scripts/sorgu.sql")
    expect(path("kontrol listesi.md")).toBe("references/kontrol-listesi.md")
    expect(path("..gizli.v2.txt")).toBe("references/gizli.v2.txt")
    expect(path("<b>x</b>.html")).toBe("references/b-x-b-.html")
  })

  it("Türkçe harf karşılığına döner; ayrışık (NFD) yazılmış ad da", () => {
    expect(path("şablon.md")).toBe("references/sablon.md")
    expect(path("şablon.md".normalize("NFD"))).toBe("references/sablon.md")
    expect(path("İHALE Şartı.md".normalize("NFD"))).toBe("references/IHALE-Sarti.md")
  })

  it("uzun ad uzantısıyla 64 karakter; boş kalan ada kullanılmayan ilk dosya-N", () => {
    expect(path(`${"a".repeat(90)}.yaml`)).toBe(`references/${"a".repeat(59)}.yaml`)
    expect(path("---.md")).toBe("references/dosya-1.md")
    expect(path("---.md", new Set(["references/dosya-1.md", "references/dosya-3.md"]))).toBe("references/dosya-2.md")
    expect(path("日本.py", new Set(["references/dosya-1.md"]))).toBe("scripts/dosya-1.py")
  })

  it("üretilen her yol form şemasından geçer", () => {
    const files = ["şablon (1).md", "---.TXT", `${"ğ".repeat(80)}.py`, "SKILL.md.txt", "-_.js"].map((n) => ({
      path: path(n),
      text: "x",
    }))
    const values = { slug: "a", title: "A", kind: "task", category: "", description: "a", body: "a", tool_scope: [] }
    expect(skillSchemaFor(TENANT_LIMITS_DEFAULT).safeParse({ ...values, files }).error).toBeUndefined()
  })
})

describe("boyut ve okuma", () => {
  const limits = { ...TENANT_LIMITS_DEFAULT, skill_total_max_bytes: 10, skill_files_max: 2 }

  it("sunucu gibi sayar: CRLF tek bayt, ayrışık harf birleşik", () => {
    expect(bytesOf("a\r\nb\r\n")).toBe(4)
    expect(bytesOf("ş".normalize("NFD"))).toBe(2)
  })

  it("tam sınır geçer, bir bayt fazlası geçmez; yeri değişen dosyanın eski hâli düşülür", () => {
    const files = [
      { path: "a.md", text: "123456" },
      { path: "b.md", text: "12" },
    ]
    expect(rejectTotal("12", -1, files, limits)).toBeNull()
    expect(rejectTotal("123", -1, files, limits)).toBe("toplam 10\u00a0bayt sınırını aşıyor.")
    expect(rejectTotal("12345678", 0, files, limits)).toBeNull()
    expect(rejectTotal("123456789", 0, files, limits)).not.toBeNull()
  })

  it("okumadan ret: sınırın 3 katı + 3 baytı aşan, metin olmayan, SKILL.md", () => {
    const sized = (n: number, name = "a.md") => new File(["x".repeat(n)], name)
    expect(rejectUnread(sized(33), limits)).toBeNull()
    expect(rejectUnread(sized(34), limits)).toBe("toplam 10\u00a0bayt sınırını aşıyor.")
    expect(rejectUnread(sized(1, "logo.png"), limits)).toBe("yalnız metin dosyası eklenebilir.")
    expect(rejectUnread(sized(1, "Skill.MD"), limits)).toMatch(/yönergenin kendisi/)
  })

  it("sayı dolunca yalnız var olan yolun yerine geçilir; aynı seçimde iki kez aynı yol reddedilir", () => {
    const files = [
      { path: "a.md", text: "" },
      { path: "b.md", text: "" },
    ]
    expect(placeFile("b.md", files, limits, none)).toEqual({ index: 1 })
    expect(placeFile("c.md", files, limits, none)).toEqual({ reason: "en çok 2 dosya." })
    expect(placeFile("b.md", files, limits, new Set(["b.md"]))).toEqual({
      reason: "bu seçimdeki başka bir dosyayla aynı yola düşüyor (b.md).",
    })
  })

  it("UTF-8 metni BOM'suz okur; windows-1254, NUL ve resim kodlama hatası, okunamayan dosya ayrı", async () => {
    const encoding = { reason: "metin olarak okunamadı. UTF-8 olarak kaydedip yeniden seç." }
    const bytes = (...b: number[]) => new File([new Uint8Array(b)], "a.txt")
    expect(await readText(bytes(0xef, 0xbb, 0xbf, 0x61))).toEqual({ text: "a" })
    expect(await readText(bytes(0x61, 0xfe, 0xfd))).toEqual(encoding) // windows-1254 "aşı"
    expect(await readText(bytes(0x61, 0x00))).toEqual(encoding)
    expect(await readText(bytes(0x89, 0x50, 0x4e, 0x47))).toEqual(encoding)
    const gone = new File([], "a.md")
    vi.spyOn(gone, "arrayBuffer").mockRejectedValue(new Error("NotReadableError"))
    expect(await readText(gone)).toEqual({ reason: "Dosya okunamadı. Yeniden seçip dene." })
  })
})

describe("yönergede adı geçen dosya", () => {
  const missing = (body: string, ...paths: string[]) =>
    missingFiles(
      body,
      "teklif",
      paths.map((path) => ({ path, text: "" }))
    )

  it("kendi kısa adıyla ya da öneksiz geçen, ekli olmayan yol bir kez döner", () => {
    const body = "python skills/teklif/scripts/a.py ara; scripts/a.py ve `references/liste.md`. Bkz. references/b.txt."
    expect(missing(body)).toEqual(["scripts/a.py", "references/liste.md", "references/b.txt"])
    expect(missing(body, "scripts/a.py", "references/b.txt")).toEqual(["references/liste.md"])
    expect(missing("./scripts/a.py, references/şablon.md".normalize("NFD"))).toEqual([
      "scripts/a.py",
      "references/şablon.md",
    ])
  })

  it("başka skill'in dosyası ve başka yolun parçası uyarı vermez", () => {
    expect(
      missing("skills/rapor/scripts/a.py, docs/references/x.md, https://a.co/scripts/x.js, myscripts/a.py")
    ).toEqual([])
  })
})
