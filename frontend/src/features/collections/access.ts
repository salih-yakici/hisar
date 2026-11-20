/** Kişinin koleksiyondaki kademesi (YT3): düğmeler sunucunun döndürdüğü `access`'e göre, rol adına bakılmaz. */
import type { Collection } from "./types"

const RANK = { use: 1, view: 2, edit: 3, delete: 4 } as const

export function collectionLevels(c: Pick<Collection, "access" | "view_groups">) {
  const rank = RANK[c.access as keyof typeof RANK] ?? 0
  return {
    view: rank >= RANK.view,
    edit: rank >= RANK.edit,
    delete: rank >= RANK.delete,
    /** Erişim ve API ayarı yalnızca modül izniyle; sunucu kademe gruplarını yalnızca ona döner */
    changeAccess: c.view_groups != null,
  }
}
