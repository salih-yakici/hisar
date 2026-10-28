import { readFileSync } from "node:fs"
import { join } from "node:path"
import { describe, expect, it } from "vitest"

import { ApiError } from "@/lib/api-client"
import { ERROR_MESSAGES, errorMessage, errorReference } from "@/lib/errors"

const CONTRACT = readFileSync(join(import.meta.dirname, "../../../docs/03-api-sozlesmesi.md"), "utf8")

describe("hata kodu eşlemesi", () => {
  it("docs/03'teki her hata kodunun Türkçe karşılığı var (sözleşme ile arayüz ayrışmaz)", () => {
    const codes = [...CONTRACT.matchAll(/^\| `([a-z_]+)` \|/gm)].map((m) => m[1])
    expect(codes.length).toBeGreaterThan(20)
    expect(codes.filter((c) => !(c in ERROR_MESSAGES))).toEqual([])
  })

  it("bilinmeyen kod genel mesaja düşer, ham kod gösterilmez", () => {
    const msg = errorMessage(new ApiError(500, "yeni_bir_hata", "rid-1"))
    expect(msg).toBe(ERROR_MESSAGES.unexpected_error)
    expect(msg).not.toContain("yeni_bir_hata")
  })

  it("mesajlar Türkçe ve ne yapılacağını söyler (nokta ile biten cümle)", () => {
    for (const [code, msg] of Object.entries(ERROR_MESSAGES)) {
      expect(msg, code).toMatch(/[.]$/)
      expect(msg, code).not.toMatch(/\b(error|failed|invalid|please)\b/i)
    }
  })

  it("koruma engelinde kural adı gösterilir; kelime listesinde kelime değil yalnızca listenin adı (ADR-031)", () => {
    const blocked = (issue: string) => new ApiError(400, "content_blocked", "r", [{ field: "rule", issue }])
    expect(errorMessage(blocked("TCKN"))).toContain("TC kimlik numarası")
    expect(errorMessage(blocked("PROJE_KODU"))).toContain("PROJE_KODU") // kurumun kendi kalıbının adı
    expect(errorMessage(blocked("word"))).toContain("gizli ifade listesi")
    expect(errorMessage(new ApiError(400, "content_blocked", "r"))).toBe(ERROR_MESSAGES.content_blocked)
    // Günlük anahtar oluşturma sınırı: genel "çok fazla deneme" değil, sınır ve ne yapılacağı
    expect(errorMessage(new ApiError(429, "key_create_limit", "r", [{ field: "limit", issue: "10" }]))).toContain(
      "sınırını (10 anahtar) aştın"
    )
    // Anlamsal koruyucu cevabı engeller (AK): ileti kullanıcının mesajını suçlamaz
    expect(errorMessage(blocked("GUARD_TEHDIT"))).toBe(
      "Asistanın cevabı koruma kuralına takıldı (tehdit içeriği) ve gösterilmedi. Soruyu farklı biçimde sor."
    )
  })

  it("destek için istek kimliği taşınır", () => {
    expect(errorReference(new ApiError(403, "forbidden", "abc123"))).toBe("abc123")
    expect(errorReference(new Error("x"))).toBeNull()
  })
})

describe("şablon kataloğu nedeni (SK)", () => {
  it("kuralın nedeni iletiye eklenir", () => {
    const e = new ApiError(422, "template_invalid", null, [{ field: "reason", issue: "Bilinmeyen araç: rm" }])
    expect(errorMessage(e)).toMatch(/katalog kurallarına uymuyor.*Neden: Bilinmeyen araç: rm/)
  })
})
