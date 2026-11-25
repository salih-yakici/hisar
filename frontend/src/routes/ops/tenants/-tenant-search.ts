/** Kurum kokpitinin sekmesi (`?tab=`). Eski Türkçe değer (?tab=ozet) varsayılan sekmeye düşer; geçiş kodu yok (DZ5,
 * TL 2026-11-22). */
import { z } from "zod"

export const TENANT_TABS = ["overview", "health", "settings", "billing"] as const
export type Tab = (typeof TENANT_TABS)[number]

export const tenantSearchSchema = z.object({ tab: z.enum(TENANT_TABS).optional().catch(undefined) })
