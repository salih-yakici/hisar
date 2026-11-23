/** Kurum kokpitinin sekmesi (`?tab=`). Eski Türkçe değer (?tab=ozet) varsayılan sekmeye düşer; geçiş kodu yok (DZ5,
 * TL 2026-11-22). */
import { z } from "zod"

const TABS = ["overview", "health", "settings", "billing"] as const
export type Tab = (typeof TABS)[number]

export const tenantSearchSchema = z.object({ tab: z.enum(TABS).optional().catch(undefined) })
