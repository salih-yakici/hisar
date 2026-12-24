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

  it("404 varlığı ele vermez: silinmiş ile paylaşılmayan proje aynı cümle, kurum yöneticiliğini anar", () => {
    const msg = errorMessage(new ApiError(404, "project_not_found", "r"))
    expect(msg).toBe(
      "Bu proje silinmiş olabilir ya da seninle paylaşılmıyor. Projeyi yalnızca sahibi ve paylaştığı kişiler açar; kurum yöneticiliği tek başına yetmez. Açman gerekiyorsa proje sahibinden seni eklemesini iste."
    )
  })
})

describe("hazır prompt hata kodları (PPY)", () => {
  it("iki kodun Türkçe metni: ne yapılacağını söyler", () => {
    expect(errorMessage(new ApiError(404, "project_prompt_not_found", "r"))).toBe(
      "Bu hazır prompt bulunamadı; silinmiş olabilir. Sayfayı yenileyip tekrar dene."
    )
    expect(errorMessage(new ApiError(409, "project_prompt_limit_reached", "r"))).toBe(
      "Bu projeye daha fazla hazır prompt eklenemiyor. Yer açmak için kullanmadığın bir hazır prompt'u sil; sınırı kurum yöneticin belirler."
    )
  })

  it("İngilizcesi var", async () => {
    await setLanguage("en")
    try {
      expect(messageForCode("project_prompt_not_found")).toBe(
        "This saved prompt wasn't found; it may have been deleted. Refresh the page and try again."
      )
      expect(messageForCode("project_prompt_limit_reached")).toBe(
        "No more saved prompts can be added to this project. To make room, delete one you no longer use; your organization admin sets the limit."
      )
    } finally {
      await setLanguage("tr")
    }
  })
})

describe("proje paylaşımı hata kodları (PPY)", () => {
  it("çakışma: kaydedilmediğini ve ne yapılacağını söyler, neyin değiştiğini iddia etmez", () => {
    const msg = errorMessage(new ApiError(409, "project_conflict", "r"))
    expect(msg).toBe(
      "Sen düzenlerken bu proje değişti, bu yüzden değişikliğin kaydedilmedi. Projenin güncel hâline bakıp yeniden kaydet."
    )
    expect(msg).not.toMatch(/talimat|başkası/i)
  })

  it("paylaşım kapalı: paylaşımların silinmediğini söyler", () => {
    expect(errorMessage(new ApiError(403, "project_sharing_disabled", "r"))).toBe(
      "Kurumunda proje paylaşımı kapalı. Paylaşımlar silinmedi; yeniden açılınca geri gelir. Kendi projelerini kullanmaya devam edebilirsin; paylaşımın açılması için kurum yöneticine yaz."
    )
  })

  it("İngilizcesi var", async () => {
    await setLanguage("en")
    try {
      expect(messageForCode("project_conflict")).toBe(
        "This project changed while you were editing, so your change wasn't saved. Check the project's current state and save again."
      )
      expect(messageForCode("project_sharing_disabled")).toBe(
        "Project sharing is turned off in your organization. Shares weren't deleted; they come back when sharing is turned on again. You can keep using your own projects; ask your organization admin about turning sharing on."
      )
    } finally {
      await setLanguage("tr")
    }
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

  it("talimat kurumun denetim sınırından uzunsa ne yapılacağını söyler (PPY)", () => {
    expect(talimat(new ApiError(422, "guard_text_too_long", "r"))).toBe(
      "Denetlenecek metin çok uzun. Metni kısaltıp tekrar dene."
    )
  })

  it("İngilizce: talimat metni ve neden çevrilir", async () => {
    await setLanguage("en")
    try {
      expect(talimat(blocked("TELEFON"))).toBe(
        "Your instructions were blocked by your organization's security rules and weren't saved. Reason: Personal data (phone number). Edit the instructions and save again. Your organization's administrators set these rules."
      )
      expect(messageForCode("project_not_found")).toBe(
        "This project may have been deleted, or it isn't shared with you. Only its owner and the people it's shared with can open it; being an organization admin isn't enough on its own. If you need it, ask the project owner to add you."
      )
    } finally {
      await setLanguage("tr")
    }
  })
})
