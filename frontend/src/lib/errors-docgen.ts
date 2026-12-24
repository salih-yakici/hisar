/** Sunum şablonu ve logo hata kodları (SM, docgen): `errors.ts`'deki tek tabloya katılır (ERROR_MESSAGES).
 * Studio katalog şablonunun `template_invalid` / `template_not_found` kodlarından ayrı adlar: `presentation_template_*`. */
import type { DetailMessage } from "@/lib/error-details"
import { k, translate } from "@/lib/i18n"
import { lookup } from "@/lib/lookup"

const TEMPLATE_INVALID = k(
  "Şablon kullanılamıyor: dosya bozuk, parolalı ya da gerekli yerleşimler eksik. PowerPoint'te düzeltip .pptx ya da .potx olarak yeniden yükle."
)

export const DOCGEN_ERRORS: Record<string, string> = {
  presentation_template_invalid: TEMPLATE_INVALID,
  presentation_template_not_found: k("Bu sunum şablonu artık yok; silinmiş olabilir. Listeyi yenileyip tekrar seç."),
  template_macro: k("Şablonda makro var. Makrosuz .pptx ya da .potx olarak kaydedip yeniden yükle."),
  template_external_link: k(
    "Şablonda dış bağlantı ya da gömülü nesne var. Bağlantıları ve gömülü nesneleri kaldırıp yeniden yükle."
  ),
  template_has_slides: k(
    "Şablonda slayt var. Slaytları silip yalnızca yerleşimleri olan bir şablon olarak kaydet, sonra yeniden yükle."
  ),
  template_too_large: k("Şablon dosyası çok büyük. Görselleri sıkıştırıp sınırın altındaki bir dosya yükle."),
  template_limit_reached: k("Sunum şablonu sınırına ulaştın. Kullanmadığın bir şablonu silip tekrar dene."),
  logo_invalid: k("Logo kullanılamıyor. PNG ya da JPEG biçiminde, sınırın altındaki bir görsel yükle."),
  docgen_unavailable: k("Sunum motoruna şu an ulaşılamıyor. Birkaç dakika sonra tekrar dene."),
  docgen_timeout: k("Sunum motoru yoğun ya da iş süre sınırını aştı. Biraz sonra tekrar dene."),
}

/** `presentation_template_invalid` neden kodu (docs/03: `details` reason) → Türkçe neden; ham kod gösterilmez. */
const INVALID_REASONS = {
  corrupt: k("Dosya açılamıyor; bozuk ya da .pptx / .potx değil."),
  encrypted: k("Dosya parolalı; parolasız kaydet."),
  not_presentation: k("Dosya bir PowerPoint sunusu ya da şablonu değil."),
  unsupported: k("Şablonda desteklenmeyen içerik var."),
  missing_layouts: k("Şablonda gerekli yerleşimler yok."),
} as const

/** Eksik yerleşim adları sunucu iletisinde (`<sınıf>: <adlar>`; iç aktarım ayrıntıda yalnızca ASCII geçirir). */
function missingLayouts(serverMessage: string | null): string | null {
  const names = serverMessage?.split(": ").slice(1).join(": ").trim().replace(/\.$/, "")
  return names ? translate("Şablonda şu yerleşimler yok: {{names}}.", { names }) : null
}

export const DOCGEN_DETAIL_MESSAGES = {
  presentation_template_invalid: (detail, error) => {
    const code = detail("reason")
    const known = lookup(INVALID_REASONS, code)
    if (!known) return null
    const reason = (code === "missing_layouts" && missingLayouts(error.serverMessage)) || translate(known)
    return translate("{{message}} Neden: {{reason}}", {
      message: translate(TEMPLATE_INVALID),
      reason,
    })
  },
} satisfies Record<string, DetailMessage>
