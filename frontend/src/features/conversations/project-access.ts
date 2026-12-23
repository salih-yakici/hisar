/** Projedeki yetki ve paylaşım özeti (PPY, ADR-110 Ek 1): hangi düğme kime görünür ve kimlerin gördüğü tek yerde.
 * Yaptırım sunucuda. */
import type { TFunction } from "i18next"

import { projectAccessValues } from "@/lib/api-types.gen"
import { enumMap } from "@/lib/enum-map"
import type { Conversation } from "@/lib/chat/api"
import { k } from "@/lib/i18n"
import type { Project } from "./api"

interface AccessRights {
  /** Paylaşır, siler */
  owner: boolean
  /** Adı, talimatı ve prompt'ları yazar */
  edit: boolean
  /** Başkasının projesinde rozet; sahipte yok */
  badge: string | null
}

/** Yetkiye göre haklar ve rozet metni (çeviri anahtarı). */
export const ACCESS_RIGHTS = enumMap(projectAccessValues)<AccessRights>({
  owner: { owner: true, edit: true, badge: null },
  edit: { owner: false, edit: true, badge: k("Düzenleyebilir") },
  view: { owner: false, edit: false, badge: k("Görüntüleyebilir") },
})

/** Yetki yanıtta yoksa en dar yetki: düğme fazla görünmez. */
export const rightsOf = (p: Project) => ACCESS_RIGHTS[p.access ?? "view"]

type Sharing = NonNullable<Project["sharing"]>

const countsOf = (t: TFunction, { users, groups }: Sharing) => [
  ...(users ? [t("{{count}} kişi", { count: users })] : []),
  ...(groups ? [t("{{count}} departman", { count: groups })] : []),
]

/** Kendi kartının rozeti: "2 kişi, 1 departman"; paylaşılmadıysa null. */
export const sharedCounts = (t: TFunction, sharing: Sharing) => countsOf(t, sharing).join(", ") || null

/** Sahibinden başka gören var mı (kişi, departman ya da bütün kurum). */
export const seenByOthers = ({ sharing }: Project) =>
  !!sharing && (sharing.everyone || sharing.users + sharing.groups > 0)

/** Proje sayfasında kimler görüyor; sahibi kendini de sayar. Ötekilere yalnızca sayı döner (güvenlik şartı 2.11). */
export function whoSees(t: TFunction, sharing: Sharing | null | undefined, own: boolean) {
  if (sharing?.everyone) return t("Kurumdaki herkes görüyor")
  const [first, second] = sharing ? countsOf(t, sharing) : []
  if (!first) return own ? t("Yalnızca sen görürsün") : null
  if (own) {
    return second
      ? t("Sen, {{first}} ve {{second}} görüyor", { first, second })
      : t("Sen ve {{first}} görüyor", { first })
  }
  return second ? t("{{first}} ve {{second}} görüyor", { first, second }) : t("{{first}} görüyor", { first })
}

/** Sohbetin projesine artık erişim yok (docs/03 › Erişimin kalkması). `projectId`: sohbet proje sayfasında açık; ilk cevap
 * beklenirken erişim kalktıysa sohbet projesiz kaydedilir, geçmişte projesi yoktur. */
export const lostProject = (c: Conversation | undefined, projectId?: string) =>
  c !== undefined && (c.project_lost || (projectId !== undefined && !c.project_id))
