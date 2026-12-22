import { describe, expect, it } from "vitest"

import { ApiError } from "@/lib/api-error"
import { errorMessage, messageForCode } from "@/lib/errors"
import { setLanguage } from "@/lib/i18n"

const RULES = "Bu kuralları kurumunun yöneticileri belirler."
const blocked = (rule?: string, tenantMessage?: string) =>
  new ApiError(
    400,
    "content_blocked",
    "r",
    [
      ...(rule ? [{ field: "rule", issue: rule }] : []),
      { field: "side", issue: "input" },
      ...(tenantMessage ? [{ field: "message", issue: "tenant" }] : []),
    ],
    tenantMessage ?? null
  )

describe("proje hata kodları (KPA)", () => {
  it("üç kodun Türkçe metni: ne yapılacağını söyler, nokta ile biter", () => {
    expect(messageForCode("project_limit_reached")).toBe(
      "Proje sınırına ulaştın. Yeni proje açmak için kullanmadığın bir projeyi sil; sınırı kurum yöneticin belirler."
    )
    expect(messageForCode("projects_disabled")).toBe(
      "Kurum yöneticin projeleri kapattı. Projelerin silinmedi; yeniden açıldığında burada görünür. Sohbet etmeye genel sohbetten devam edebilirsin."
    )
    for (const code of ["project_not_found", "project_limit_reached", "projects_disabled"])
      expect(messageForCode(code), code).toMatch(/[.]$/)
  })

  it("404 varlığı ele vermez: silinmiş ile başkasının projesi aynı cümle, kurum yöneticisini anar", () => {
    const msg = errorMessage(new ApiError(404, "project_not_found", "r"))
    expect(msg).toBe(
      "Bu proje silinmiş ya da sana ait değil. Projeler yalnızca sahibine görünür; kurum yöneticileri de açamaz."
    )
  })
})

describe("proje talimatı koruma engeli (KPA)", () => {
  const talimat = (error: unknown) => errorMessage(error, "instructions")

  it("neden varsa talimata özgü metin, nedenle", () => {
    expect(talimat(blocked("TELEFON"))).toBe(
      `Talimat kurumunun güvenlik kurallarına takıldı ve kaydedilmedi. Neden: Kişisel veri (telefon numarası). Talimatı düzenleyip yeniden kaydet. ${RULES}`
    )
  })

  it("neden yoksa nedensiz metin; ham kural kodu görünmez", () => {
    expect(talimat(blocked())).toBe(
      `Talimat kurumunun güvenlik kurallarına takıldı ve kaydedilmedi. Talimatı düzenleyip yeniden kaydet. ${RULES}`
    )
    expect(talimat(blocked("GUARD_X"))).not.toContain("GUARD_")
  })

  it("kurumun işaretli ret metni önce gelir (KYR)", () => {
    const text = "Bu konuda yardımcı olamıyorum."
    expect(talimat(blocked("GUARD_TOPIC", text))).toBe(`${text} ${RULES}`)
  })

  it("başka hata kodun kendi metni; alan verilmezse koruma engeli mesaj metni (bugünkü gibi)", () => {
    expect(talimat(new ApiError(409, "project_limit_reached", "r"))).toBe(messageForCode("project_limit_reached"))
    expect(talimat(new Error("x"))).toBe(messageForCode("unexpected_error"))
    expect(errorMessage(blocked("TELEFON"))).toContain("Mesajın güvenlik kurallarına takıldı")
  })

  it("İngilizce: talimat metni ve neden çevrilir", async () => {
    await setLanguage("en")
    try {
      expect(talimat(blocked("TELEFON"))).toBe(
        "Your instructions were blocked by your organization's security rules and weren't saved. Reason: Personal data (phone number). Edit the instructions and save again. Your organization's administrators set these rules."
      )
      expect(messageForCode("project_not_found")).toBe(
        "This project was deleted or isn't yours. Projects are visible only to their owner; organization admins can't open them either."
      )
    } finally {
      await setLanguage("tr")
    }
  })
})
