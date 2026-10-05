/** Erişim grupları: kullanıcılar ve koleksiyonlar aynı kural (docs/03). */
import { z } from "zod"

import { translate } from "@/lib/i18n"

/** Backend ile hizalı: grup ^[a-z0-9][a-z0-9_-]{0,40}$, en fazla 20 (docs/03). */
export const GROUP_PATTERN = /^[a-z0-9][a-z0-9_-]{0,40}$/
export const MAX_GROUPS = 20

/** "Finans, ik ,  finans" → ["finans", "ik"]: virgülle ayrılır, küçük harfe çevrilir, tekrar atılır. */
export function parseGroups(text: string): string[] {
  const seen = new Set<string>()
  for (const raw of text.split(",")) {
    // Yerelden bağımsız: grup adı ASCII tanımlayıcı. tr-TR kuralı "IK" → "ık" yapardı ve desen reddederdi
    const g = raw.trim().toLowerCase()
    if (g) seen.add(g)
  }
  return [...seen]
}

export const groupsField = z.string().transform((text, ctx) => {
  const groups = parseGroups(text)
  const bad = groups.find((g) => !GROUP_PATTERN.test(g))
  if (bad) {
    ctx.addIssue({
      code: "custom",
      message: translate(
        "“{{bad}}” geçersiz: küçük harf, rakam, - ve _ kullan (Türkçe karakter yok), en fazla 41 karakter.",
        { bad }
      ),
    })
    return z.NEVER
  }
  if (groups.length > MAX_GROUPS) {
    ctx.addIssue({ code: "custom", message: translate("En fazla {{n}} grup.", { n: MAX_GROUPS }) })
    return z.NEVER
  }
  return groups
})
