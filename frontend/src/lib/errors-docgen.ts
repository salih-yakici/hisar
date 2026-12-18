/** Sunum şablonu ve logo hata kodları (SM, docgen): `errors.ts`'deki tek tabloya katılır (ERROR_MESSAGES).
 * Studio katalog şablonunun `template_invalid` / `template_not_found` kodlarından ayrı adlar: `presentation_template_*`. */
import { k } from "@/lib/i18n"

export const DOCGEN_ERRORS: Record<string, string> = {
  presentation_template_invalid: k(
    "Şablon kullanılamıyor: dosya bozuk, parolalı ya da gerekli yerleşimler eksik. PowerPoint'te düzeltip .pptx ya da .potx olarak yeniden yükle."
  ),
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
}
