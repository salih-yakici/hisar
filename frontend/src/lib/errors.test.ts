import { readFileSync } from "node:fs"
import { join } from "node:path"
import { describe, expect, it } from "vitest"

import { ApiError } from "@/lib/api-error"
import { ACCESS_ERRORS } from "@/lib/errors-access"
import { AGENT_API_ERRORS } from "@/lib/errors-agent-api"
import { CONNECTION_ERRORS } from "@/lib/errors-connections"
import { SANDBOX_ERRORS } from "@/lib/errors-sandbox"
import { SSO_ERRORS } from "@/lib/errors-sso"
import { VOICE_ERRORS } from "@/lib/errors-voice"
import { errorMessage, errorReference, messageForCode } from "@/lib/errors"
import { translate } from "@/lib/i18n"

const CONTRACT = readFileSync(join(import.meta.dirname, "../../../docs/03-api-sozlesmesi.md"), "utf8")
const CODES = [...CONTRACT.matchAll(/^\| `([a-z_]+)` \|/gm)].map((m) => m[1])
/** docs/03 tablosunda olmayan kodlar: istemcide oluşanlar ve alan dosyalarının kayıtları. */
const OTHER_CODES = [
  "network_error",
  "service_unavailable",
  "unexpected_error",
  "mcp_url_not_public",
  "mcp_url_unresolvable",
  ...Object.keys({ ...VOICE_ERRORS, ...ACCESS_ERRORS, ...SANDBOX_ERRORS }),
]
/** `errors.ts`'deki tek tabloya katılan alan dosyaları. */
const DOMAIN_TABLES = {
  VOICE_ERRORS,
  ACCESS_ERRORS,
  SANDBOX_ERRORS,
  CONNECTION_ERRORS,
  AGENT_API_ERRORS,
  SSO_ERRORS,
}
const UNEXPECTED = messageForCode("unexpected_error")

describe("hata kodu eşlemesi", () => {
  it("docs/03'teki her hata kodunun Türkçe karşılığı var (sözleşme ile arayüz ayrışmaz)", () => {
    expect(CODES.length).toBeGreaterThan(20)
    expect(CODES.filter((c) => c !== "unexpected_error" && messageForCode(c) === UNEXPECTED)).toEqual([])
  })

  it("bilinmeyen kod genel mesaja düşer, ham kod gösterilmez", () => {
    const msg = errorMessage(new ApiError(500, "yeni_bir_hata", "rid-1"))
    expect(msg).toBe(UNEXPECTED)
    expect(msg).not.toContain("yeni_bir_hata")
  })

  it("mesajlar Türkçe ve ne yapılacağını söyler (nokta ile biten cümle)", () => {
    for (const code of new Set([...CODES, ...OTHER_CODES])) {
      const msg = messageForCode(code)
      expect(msg, code).toMatch(/[.]$/)
      expect(msg, code).not.toMatch(/\b(error|failed|invalid|please)\b/i)
    }
  })

  it("koruma engelinde kural adı gösterilir; kelime listesinde kelime değil yalnızca listenin adı (ADR-031)", () => {
    const blocked = (issue: string) => new ApiError(400, "content_blocked", "r", [{ field: "rule", issue }])
    expect(errorMessage(blocked("TCKN"))).toContain("TC kimlik numarası")
    expect(errorMessage(blocked("PROJE_KODU"))).toContain("PROJE_KODU") // kurumun kendi kalıbının adı
    expect(errorMessage(blocked("word"))).toContain("gizli ifade listesi")
    expect(errorMessage(new ApiError(400, "content_blocked", "r"))).toBe(messageForCode("content_blocked"))
    // Günlük anahtar oluşturma sınırı: genel "çok fazla deneme" değil, sınır ve ne yapılacağı
    expect(errorMessage(new ApiError(429, "key_create_limit", "r", [{ field: "limit", issue: "10" }]))).toContain(
      "sınırını (10 anahtar) aştın"
    )
    // Anlamsal koruyucu cevabı engeller (AK): ileti kullanıcının mesajını suçlamaz
    expect(errorMessage(blocked("GUARD_TEHDIT"))).toBe(
      "Asistanın cevabı koruma kuralına takıldı (tehdit içeriği) ve gösterilmedi. Soruyu farklı biçimde sor."
    )
  })

  it("alan dosyalarındaki her kod kendi iletisini verir (bir kod tek tabloda; ezilen satır yok)", () => {
    const seen = new Map<string, string>()
    for (const [table, codes] of Object.entries(DOMAIN_TABLES)) {
      for (const [code, message] of Object.entries(codes)) {
        expect(seen.get(code), `${code}: ${table}`).toBeUndefined()
        seen.set(code, table)
        expect(messageForCode(code), code).toBe(translate(message))
      }
    }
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

describe("ayrıntıdan ileti kayıt defteri (DZ5 adım 11)", () => {
  const detail = (field: string, issue: string) => ({ field, issue })
  it("dört eski dal aynı iletiyi verir", () => {
    expect(errorMessage(new ApiError(429, "key_create_limit", "r", [detail("limit", "5")]))).toContain("(5 anahtar)")
    expect(errorMessage(new ApiError(400, "content_blocked", "r", [detail("rule", "IBAN")]))).toBe(
      "Mesajın kurumun koruma kuralına takıldı: IBAN. Bu bilgiyi çıkarıp tekrar dene."
    )
    expect(errorMessage(new ApiError(400, "content_blocked", "r", [detail("rule", "GUARD_TEHDIT")]))).toContain(
      "(tehdit içeriği)"
    )
    expect(
      errorMessage(
        new ApiError(409, "sandbox_domain_limit_reached", "r", [
          detail("limit", "100"),
          detail("current", "99"),
          detail("adding", "3"),
        ])
      )
    ).toContain("İzin listesi sınırı 100 alan adı; listede 99 var, 3 yeni")
    expect(errorMessage(new ApiError(422, "template_invalid", "r", [detail("reason", "x")]))).toContain("Neden: x")
  })

  it("avatar sınırları sabitten, ayrıntısız kodda düz ileti", () => {
    expect(errorMessage(new ApiError(413, "avatar_too_large", "r"))).toBe("Görsel çok büyük. En fazla 1 MB yükle.")
    expect(errorMessage(new ApiError(409, "key_create_limit", "r"))).toBe(messageForCode("key_create_limit"))
  })
})
