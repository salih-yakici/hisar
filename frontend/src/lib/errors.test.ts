import { readFileSync } from "node:fs"
import { join } from "node:path"
import { describe, expect, it } from "vitest"

import { ApiError } from "@/lib/api-error"
import { categoryValues } from "@/lib/api-types.gen"
import { ACCESS_ERRORS } from "@/lib/errors-access"
import { AGENT_API_ERRORS } from "@/lib/errors-agent-api"
import { CONNECTION_ERRORS } from "@/lib/errors-connections"
import { DOCGEN_ERRORS } from "@/lib/errors-docgen"
import { EVALUATION_ERRORS } from "@/lib/errors-evaluations"
import { PROJECT_ERRORS } from "@/lib/errors-projects"
import { SANDBOX_ERRORS } from "@/lib/errors-sandbox"
import { SSO_ERRORS } from "@/lib/errors-sso"
import { VOICE_ERRORS } from "@/lib/errors-voice"
import { errorMessage, errorReference, guardRuleLabel, isInputBlock, messageForCode } from "@/lib/errors"
import { setLanguage, translate } from "@/lib/i18n"

const CONTRACT = readFileSync(join(import.meta.dirname, "../../../docs/03-api-sozlesmesi.md"), "utf8")
const CODES = [...CONTRACT.matchAll(/^\| `([a-z_]+)` \|/gm)].map((m) => m[1])
/** docs/03 tablosunda olmayan kodlar: istemcide oluşanlar ve alan dosyalarının kayıtları. */
const OTHER_CODES = [
  "network_error",
  "service_unavailable",
  "unexpected_error",
  "mcp_url_not_public",
  "mcp_url_unresolvable",
  ...Object.keys({ ...VOICE_ERRORS, ...ACCESS_ERRORS, ...SANDBOX_ERRORS, ...DOCGEN_ERRORS }),
]
/** `errors.ts`'deki tek tabloya katılan alan dosyaları. */
const DOMAIN_TABLES = {
  VOICE_ERRORS,
  ACCESS_ERRORS,
  SANDBOX_ERRORS,
  CONNECTION_ERRORS,
  AGENT_API_ERRORS,
  SSO_ERRORS,
  DOCGEN_ERRORS,
  EVALUATION_ERRORS,
  PROJECT_ERRORS,
}
const UNEXPECTED = messageForCode("unexpected_error")

describe("hata kodu eşlemesi", () => {
  it("docs/03'teki her hata kodunun Türkçe karşılığı var (sözleşme ile arayüz ayrışmaz)", () => {
    expect(CODES.length).toBeGreaterThan(20)
    expect(CODES.filter((c) => c !== "unexpected_error" && messageForCode(c) === UNEXPECTED)).toEqual([])
  })

  it("genel sohbette ek kapalı (GY): ne yapılacağını söyler, İngilizcesi var", async () => {
    const msg = errorMessage(new ApiError(403, "general_attachments_disabled", "r"))
    expect(msg).toBe(
      "Genel sohbette dosya ekleme kurumunda kapalı. Eki kaldırıp gönder ya da kurum yöneticinden açmasını iste."
    )
    await setLanguage("en")
    try {
      expect(messageForCode("general_attachments_disabled")).toBe(
        "Attaching files in general chat is turned off in your organization. Remove the attachment and send, or ask your organization admin to turn it on."
      )
    } finally {
      await setLanguage("tr")
    }
  })

  it("soru önerisi (SOS): belge yok ile yeterli metin yok ayrı iletiler, İngilizcesi var", async () => {
    expect(messageForCode("eval_no_documents")).toBe(
      "Asistanın bağlı koleksiyonlarında hazır doküman yok. Önce doküman yükle ve asistana bağla."
    )
    expect(errorMessage(new ApiError(422, "eval_no_text", "r"))).toBe(
      "Bağlı dokümanlarda soru çıkarmaya yetecek metin yok. Daha ayrıntılı bir doküman bağla ya da soruları elle ekle."
    )
    await setLanguage("en")
    try {
      expect(messageForCode("eval_no_text")).toBe(
        "The connected documents don't have enough text to suggest questions. Connect a more detailed document or add questions manually."
      )
    } finally {
      await setLanguage("tr")
    }
  })

  it("sohbette resim kodları (GR): kaynak docs/03'e eklemeden önce Türkçe karşılığı var", () => {
    expect(messageForCode("image_input_unsupported")).toBe(
      "Bu asistan resim okuyamıyor. Resmi kaldır ya da resim okuyabilen bir asistan seç."
    )
    expect(messageForCode("image_input_not_allowed")).toBe(
      "Kurumunuzda sohbette resim kapalı. Kurum yöneticisi Ayarlar › Kurum bölümünden açabilir."
    )
    expect(messageForCode("image_store_disabled")).toBe("Resim şu an kaydedilemiyor; biraz sonra tekrar dene.")
  })

  it("koşu ayrıntısı kaydı kurulumda kapalı (KAY): kaynak docs/03'e eklemeden önce karşılığı var, İngilizcesi var", async () => {
    expect(messageForCode("run_detail_disabled")).toBe(
      "Koşu ayrıntısı kaydı bu kurulumda kapalı. Açılması için operatöre başvur."
    )
    await setLanguage("en")
    try {
      expect(messageForCode("run_detail_disabled")).toBe(
        "Run detail recording is off in this installation. Ask the operator to enable it."
      )
    } finally {
      await setLanguage("tr")
    }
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
    // Taraf bilinmiyor (eski sunucu): ileti mesajı da cevabı da suçlamaz, nedeni söyler
    expect(errorMessage(blocked("GUARD_TEHDIT"))).toBe(
      "İleti güvenlik kurallarına takıldı. Neden: tehdit içeriği. Bu kuralları kurumunun yöneticileri belirler."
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

describe("sunum şablonu (SM)", () => {
  const invalid = (reason?: string, serverMessage: string | null = null) =>
    new ApiError(
      422,
      "presentation_template_invalid",
      "r",
      reason ? [{ field: "reason", issue: reason }] : [],
      serverMessage
    )
  const BASE = messageForCode("presentation_template_invalid")

  it("katalog şablonu kodlarından ayrı ileti", () => {
    expect(BASE).not.toBe(messageForCode("template_invalid"))
    expect(messageForCode("presentation_template_not_found")).not.toBe(messageForCode("template_not_found"))
  })

  it("neden kodu Türkçe nedene çevrilir, ham kod görünmez", () => {
    expect(errorMessage(invalid("encrypted"))).toBe(`${BASE} Neden: Dosya parolalı; parolasız kaydet.`)
    for (const code of ["corrupt", "encrypted", "not_presentation", "unsupported", "missing_layouts"]) {
      expect(errorMessage(invalid(code)), code).not.toContain(code)
    }
  })

  it("eksik yerleşim adları sunucu iletisinden; ileti yoksa genel neden", () => {
    expect(errorMessage(invalid("missing_layouts", "Şablonda gerekli yerleşimler yok: kapak, bölüm"))).toBe(
      `${BASE} Neden: Şablonda şu yerleşimler yok: kapak, bölüm.`
    )
    expect(errorMessage(invalid("missing_layouts"))).toBe(`${BASE} Neden: Şablonda gerekli yerleşimler yok.`)
  })

  it("bilinmeyen neden kodu ya da ayrıntısız: düz ileti", () => {
    expect(errorMessage(invalid("yeni_neden"))).toBe(BASE)
    expect(errorMessage(invalid())).toBe(BASE)
  })
})

describe("ayrıntıdan ileti kayıt defteri (DZ5 adım 11)", () => {
  const detail = (field: string, issue: string) => ({ field, issue })
  it("dört eski dal aynı iletiyi verir", () => {
    expect(errorMessage(new ApiError(429, "key_create_limit", "r", [detail("limit", "5")]))).toContain("(5 anahtar)")
    expect(errorMessage(new ApiError(400, "content_blocked", "r", [detail("rule", "IBAN")]))).toBe(
      "İleti güvenlik kurallarına takıldı. Neden: Kişisel veri (IBAN). Bu kuralları kurumunun yöneticileri belirler."
    )
    expect(errorMessage(new ApiError(400, "content_blocked", "r", [detail("rule", "GUARD_TEHDIT")]))).toContain(
      "Neden: tehdit içeriği."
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

describe("koruma engeli: taraf ve neden (KSD)", () => {
  const blocked = (rule?: string, side?: string) =>
    new ApiError(400, "content_blocked", "r", [
      ...(rule ? [{ field: "rule", issue: rule }] : []),
      ...(side ? [{ field: "side", issue: side }] : []),
    ])
  const RULES = "Bu kuralları kurumunun yöneticileri belirler."

  it.each([
    [
      "mesaj, neden var",
      blocked("GUARD_PROMPT_ATTACK", "input"),
      `Mesajın güvenlik kurallarına takıldı ve asistana gönderilmedi. Neden: Talimat saldırısı. Mesajını düzenleyip yeniden gönderebilirsin. ${RULES}`,
    ],
    [
      "mesaj, neden yok",
      blocked(undefined, "input"),
      `Mesajın güvenlik kurallarına takıldı ve asistana gönderilmedi. Mesajını düzenleyip yeniden gönderebilirsin. ${RULES}`,
    ],
    [
      "cevap, neden var",
      blocked("TCKN", "output"),
      `Asistanın cevabı güvenlik kurallarına takıldı ve gösterilmedi. Neden: Kişisel veri (TC kimlik numarası). Sorunu farklı biçimde sormayı deneyebilirsin. ${RULES}`,
    ],
    [
      "cevap, neden yok",
      blocked(undefined, "output"),
      `Asistanın cevabı güvenlik kurallarına takıldı ve gösterilmedi. Sorunu farklı biçimde sormayı deneyebilirsin. ${RULES}`,
    ],
    [
      "taraf bilinmiyor, neden var",
      blocked("word"),
      `İleti güvenlik kurallarına takıldı. Neden: Kurumunun gizli ifade listesindeki bir ifade. ${RULES}`,
    ],
    [
      "bilinmeyen taraf değeri: taraf bilinmiyor sayılır",
      blocked("word", "middle"),
      `İleti güvenlik kurallarına takıldı. Neden: Kurumunun gizli ifade listesindeki bir ifade. ${RULES}`,
    ],
    [
      "yalnızca kod",
      new ApiError(400, "content_blocked", "r"),
      "İleti kurumunun güvenlik kurallarına takıldı. İçeriği değiştirip yeniden deneyebilirsin.",
    ],
  ])("%s", (_, error, expected) => {
    expect(errorMessage(error)).toBe(expected)
  })

  it("neden türleri: konu, kurum kalıbı, bilinmeyen GUARD_ etiketi; ham kod görünmez", () => {
    const reason = (rule: string) => errorMessage(blocked(rule, "input"))
    expect(reason("GUARD_TOPIC")).toContain("Neden: Kurumunun yasakladığı bir konu.")
    expect(reason("PROJE_KODU")).toContain('Neden: Kurumunun "PROJE_KODU" kuralı.')
    expect(reason("GUARD_X")).toContain("Neden: Kurumunun bir güvenlik kuralı.")
    expect(reason("GUARD_X")).not.toContain("GUARD_")
  })

  it("her kategori okunur adla; GUARD_ kodu iletide de koşu özetinde de ham görünmez", () => {
    for (const category of categoryValues) {
      const rule = `GUARD_${category.toUpperCase()}`
      expect(errorMessage(blocked(rule, "input")), rule).not.toContain("GUARD_")
      expect(errorMessage(blocked(rule, "output")), rule).not.toContain("GUARD_")
      expect(guardRuleLabel(rule), rule).not.toMatch(/GUARD_|güvenlik kuralı/)
    }
    expect(guardRuleLabel("GUARD_SPECIAL_CATEGORY")).toBe("Özel nitelikli veri (sağlık, din…)")
  })

  it("koşu özeti etiketi: varlık, kelime listesi ve kurum kalıbı bugünkü gibi", () => {
    expect(guardRuleLabel("TCKN")).toBe("TC kimlik numarası")
    expect(guardRuleLabel("word")).toBe("kurumun gizli ifade listesi")
    expect(guardRuleLabel("PROJE_KODU")).toBe("PROJE_KODU")
    expect(guardRuleLabel("GUARD_TEHDIT")).toBe("tehdit içeriği")
    expect(guardRuleLabel("GUARD_TOPIC")).toBe("Kurumunun yasakladığı bir konu")
  })

  it("İngilizce: taraf ve neden çevrilir", async () => {
    await setLanguage("en")
    try {
      expect(errorMessage(blocked("GUARD_PROMPT_ATTACK", "input"))).toBe(
        "Your message was blocked by security rules and wasn't sent to the assistant. Reason: Prompt attack. Edit your message and send it again. Your organization's administrators set these rules."
      )
      expect(errorMessage(blocked("TCKN", "output"))).toBe(
        "The assistant's answer was blocked by security rules and wasn't shown. Reason: Personal data (Turkish ID number). Try rephrasing your question. Your organization's administrators set these rules."
      )
      expect(errorMessage(blocked("PROJE_KODU"))).toBe(
        "The message was blocked by security rules. Reason: Your organization's \"PROJE_KODU\" rule. Your organization's administrators set these rules."
      )
    } finally {
      await setLanguage("tr")
    }
  })

  it("isInputBlock: yalnızca girdi tarafındaki koruma engeli", () => {
    expect(isInputBlock(blocked("TCKN", "input"))).toBe(true)
    expect(isInputBlock(blocked("TCKN", "output"))).toBe(false)
    expect(isInputBlock(blocked("TCKN"))).toBe(false)
    expect(isInputBlock(new ApiError(400, "validation_error", "r", [{ field: "side", issue: "input" }]))).toBe(false)
    expect(isInputBlock(new Error("x"))).toBe(false)
  })
})

describe("koruma engeli: kurumun ret metni (KYR)", () => {
  const tenant = (message: string | null, side = "input", marked = true) =>
    new ApiError(
      400,
      "content_blocked",
      "r",
      [
        { field: "rule", issue: "GUARD_TOPIC" },
        { field: "side", issue: side },
        ...(marked ? [{ field: "message", issue: "tenant" }] : []),
      ],
      message
    )
  const TEXT = "Bu konuda yardımcı olamıyorum. BT destek hattını arayabilirsin."

  it("işaretliyse kurumun metni ve sonda kuralları kimin belirlediği (girdi ve çıktı)", () => {
    const expected = `${TEXT} Bu kuralları kurumunun yöneticileri belirler.`
    expect(errorMessage(tenant(TEXT))).toBe(expected)
    expect(errorMessage(tenant(TEXT, "output"))).toBe(expected)
  })

  it("işaretsiz sunucu iletisi gösterilmez: KSD / KSD2 metinleri aynen", () => {
    const msg = errorMessage(tenant("Content blocked: GUARD_TOPIC (input)", "input", false))
    expect(msg).toBe(
      "Mesajın güvenlik kurallarına takıldı ve asistana gönderilmedi. Neden: Kurumunun yasakladığı bir konu. Mesajını düzenleyip yeniden gönderebilirsin. Bu kuralları kurumunun yöneticileri belirler."
    )
    expect(msg).not.toContain("Content blocked")
  })

  it("işaret var ama ileti boşsa KSD metnine düşer", () => {
    expect(errorMessage(tenant(null))).toContain("Mesajın güvenlik kurallarına takıldı")
    expect(errorMessage(tenant("   "))).toContain("Mesajın güvenlik kurallarına takıldı")
  })

  it("başka kodda işaretli ileti de gösterilmez", () => {
    const other = new ApiError(400, "validation_error", "r", [{ field: "message", issue: "tenant" }], "ham ileti")
    expect(errorMessage(other)).not.toContain("ham ileti")
  })

  it("İngilizce: kurumun metni aynen, sabit cümle çevrilir", async () => {
    await setLanguage("en")
    try {
      expect(errorMessage(tenant(TEXT))).toBe(`${TEXT} Your organization's administrators set these rules.`)
    } finally {
      await setLanguage("tr")
    }
  })

  it("isInputBlock kurum metniyle de girdi engelini tanır", () => {
    expect(isInputBlock(tenant(TEXT))).toBe(true)
    expect(isInputBlock(tenant(TEXT, "output"))).toBe(false)
  })
})
