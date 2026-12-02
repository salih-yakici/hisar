/**
 * Görev kademe adları tek yerde (KH adım 1): görev ekranları ve karşılama sayfası aynı metni gösterir.
 * Kademe (OT O2): 0 salt okunur · 1 öneri (yazma kuru) · 2 sahibinin onayıyla.
 */
import { k } from "@/lib/i18n"

export const TASK_LEVELS = {
  0: k("Yalnızca okur"),
  1: k("Önerir, yazmaz"),
  2: k("Sahibinin onayıyla yazar"),
  3: k("Kurallara uyanları kendisi yapar"),
  4: k("Bütün yazmaları kendisi yapar"),
} as const
