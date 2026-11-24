/** Kişinin bir kaynaktaki erişim düzeyinin etiketi (asistan ve koleksiyon kartı rozeti, kişinin kaynakları). */
import { resourceAccessOutLevelValues } from "@/lib/api-types.gen"
import { enumMap } from "@/lib/enum-map"
import { k } from "@/lib/i18n"

export const ACCESS_LABEL = enumMap(resourceAccessOutLevelValues)<string>({
  use: k("Kullanır"),
  view: k("Görür"),
  edit: k("Düzenler"),
  delete: k("Siler"),
})

/** Kart rozeti için çeviri anahtarı; en dar düzeyde (`use`) rozet yok, boş. */
export const accessLabelKey = (access: string): string =>
  access !== "use" && access in ACCESS_LABEL ? ACCESS_LABEL[access as keyof typeof ACCESS_LABEL] : ""
