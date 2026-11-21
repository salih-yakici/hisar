/** Erişim grupları: kullanıcılar, koleksiyonlar ve asistanlar aynı kural (docs/03). */
import { z } from "zod"

import { translate } from "@/lib/i18n"

/** Grup ağacında tek segment (yeni grubun adı): backend `GROUP_SEGMENT` ^[a-z0-9][a-z0-9_-]{0,40}$. */
export const GROUP_SEGMENT_PATTERN = /^[a-z0-9][a-z0-9_-]{0,40}$/
/** Grubun adı ağaçtaki yoludur (YT3 K4): `departman/finans/muhasebe`, en çok 8 segment, en çok 200 karakter. */
export const GROUP_PATTERN = /^[a-z0-9][a-z0-9_-]{0,40}(\/[a-z0-9][a-z0-9_-]{0,40}){0,7}$/
export const GROUP_PATH_MAX = 200
/** Kişinin grupları (davet / düzenleme): backend `MAX_GROUPS` kod sabiti. Kaynağın kademe listesinin sınırı kurumun
 * kısıtı `resource_groups_max` (`useGroupLimits`), bu sabit değil. */
export const USER_GROUPS_MAX = 20

/** Kaynak kademeleri (YT3 K1): kullanır ⊂ görür ⊂ düzenler ⊂ siler; her biri grup yolu listesi. */
export type AccessLevels = { allowed: string[]; view: string[]; edit: string[]; delete: string[] }

export const isGroupPath = (name: string) => name.length <= GROUP_PATH_MAX && GROUP_PATTERN.test(name)

/** Alt grubun yolu bir segment uzar; `group_depth_max` segmenti aşmamalı (backend `require_group_depth`). */
export const canAddSubgroup = (path: string, depthMax: number) => path.split("/").length + 1 <= depthMax

/** Yolun üst yolları dahil hepsi (`a/b` → `a`, `a/b`): üst gruba verilen erişim alt gruplara iner. */
export function groupAncestors(path: string): string[] {
  const parts = path.split("/")
  return parts.map((_, i) => parts.slice(0, i + 1).join("/"))
}

/** "Finans, ik ,  finans" → ["finans", "ik"]: virgülle ayrılır, küçük harfe çevrilir, tekrar atılır. */
export function parseGroups(text: string): string[] {
  const seen = new Set<string>()
  for (const raw of text.split(",")) {
    // Yerelden bağımsız: grup adı ASCII tanımlayıcı. tr-TR kuralı "IK" → "ık" yapardı ve desen reddederdi
    const g = raw
      .trim()
      .toLowerCase()
      .replace(/^\/+|\/+$/g, "")
    if (g) seen.add(g)
  }
  return [...seen]
}

export const groupsField = z.string().transform((text, ctx) => {
  const groups = parseGroups(text)
  const bad = groups.find((g) => !isGroupPath(g))
  if (bad) {
    ctx.addIssue({
      code: "custom",
      message: translate(
        "“{{bad}}” geçersiz: küçük harf, rakam, - ve _ kullan (Türkçe karakter yok); alt grubu / ile yaz (departman/finans).",
        { bad }
      ),
    })
    return z.NEVER
  }
  if (groups.length > USER_GROUPS_MAX) {
    ctx.addIssue({ code: "custom", message: translate("En fazla {{n}} grup.", { n: USER_GROUPS_MAX }) })
    return z.NEVER
  }
  return groups
})
