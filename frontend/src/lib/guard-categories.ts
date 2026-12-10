/** Koruma içerik kategorilerinin okunur adları (KS): üretilen kümeye anahtarlı (S18). Koruma ekranları ve hata
 * iletisi (`lib/errors.ts`) aynı adı gösterir; özellikler birbirini içe aktaramadığı için `lib`'de (§4.1). */
import { categoryValues } from "@/lib/api-types.gen"
import { enumMap } from "@/lib/enum-map"
import { k } from "@/lib/i18n"

export const CATEGORY = enumMap(categoryValues)<string>({
  threat: k("Tehdit / şiddet"),
  hate: k("Nefret / ayrımcılık"),
  insult: k("Hakaret / küfür"),
  sexual: k("Cinsel içerik"),
  self_harm: k("Kendine zarar"),
  special_category: k("Özel nitelikli veri (sağlık, din…)"),
  prompt_attack: k("Talimat saldırısı"),
})
