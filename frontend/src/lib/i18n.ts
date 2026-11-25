/**
 * Çoklu dil (ADR-023). Anahtar Türkçe metnin kendisidir: Türkçe kaynak dosyası yok, eksik çeviri Türkçe
 * görünür. İngilizce karşılıklar `src/locales/en/*.json` (alan başına bir dosya, birleştirilir).
 * `i18n-keys.test.ts` koddaki her t(…) / k(…) anahtarının İngilizcesi olduğunu denetler.
 */
import i18next from "i18next"
import { initReactI18next } from "react-i18next"
import { readLocal, STORAGE_KEYS, writeLocal } from "@/lib/storage"

export const LANGUAGES = ["tr", "en"] as const
export type Language = (typeof LANGUAGES)[number]
export const LANGUAGE_LABEL: Record<Language, string> = { tr: "Türkçe", en: "English" }

const en: Record<string, string> = Object.fromEntries(
  Object.values(
    import.meta.glob<Record<string, string>>("../locales/en/*.json", { eager: true, import: "default" })
  ).flatMap((file) => Object.entries(file))
)

function stored(): Language {
  return readLocal(STORAGE_KEYS.language) === "en" ? "en" : "tr"
}

void i18next.use(initReactI18next).init({
  lng: stored(),
  fallbackLng: false,
  resources: { en: { translation: en } },
  keySeparator: false,
  nsSeparator: false,
  returnEmptyString: false,
  interpolation: { escapeValue: false }, // React zaten kaçışlar
  react: { useSuspense: false },
})
syncDocument()

function syncDocument() {
  if (typeof document !== "undefined") document.documentElement.lang = currentLanguage()
}

export function currentLanguage(): Language {
  return i18next.language === "en" ? "en" : "tr"
}

/** Intl biçimleri için yerel ayar (tarih, sayı, sıralama). */
export async function setLanguage(lang: Language) {
  writeLocal(STORAGE_KEYS.language, lang)
  await i18next.changeLanguage(lang)
  syncDocument()
}

/** Bileşen dışı metin (sabit listeler, şema mesajları): çeviri anahtarı işareti; çeviri gösterirken `t(x)`. */
export const k = <T extends string>(key: T): T => key

/** React dışı yerlerde (ör. hata eşleme) anlık çeviri. */
export const translate = (key: string, options?: Record<string, unknown>) => i18next.t(key, options) as string
