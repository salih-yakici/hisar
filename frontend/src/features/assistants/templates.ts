import { DAY_MS } from "@/lib/query-timing"
import type { Template } from "./types"

/** Operatörün yayımladığı şablon (SK) ilk 14 gün "Yeni" rozetiyle görünür; yerleşik şablonda yayım zamanı yok. */
const NEW_DAYS = 14
export const isNewTemplate = (tpl: Pick<Template, "published_at">, now = Date.now()) =>
  !!tpl.published_at && now - Date.parse(tpl.published_at) < NEW_DAYS * DAY_MS
