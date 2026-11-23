/** Kişinin bir kaynaktaki erişim düzeyinin etiketi (asistan ve koleksiyon kartı rozeti, kişinin kaynakları). */
import { k } from "@/lib/i18n"

export const ACCESS_LABEL = { use: k("Kullanır"), view: k("Görür"), edit: k("Düzenler"), delete: k("Siler") } as const

/** Kart rozeti için çeviri anahtarı; en dar düzeyde (`use`) rozet yok, boş. */
export const accessLabelKey = (access: string): string =>
  access !== "use" && access in ACCESS_LABEL ? ACCESS_LABEL[access as keyof typeof ACCESS_LABEL] : ""
