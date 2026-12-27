import { DAY_MS } from "@/lib/query-timing"
import type { McpCard } from "@/lib/mcp-connections/types"
import type { Template } from "./types"

/** Operatörün yayımladığı şablon (SK) ilk 14 gün "Yeni" rozetiyle görünür; yerleşik şablonda yayım zamanı yok. */
const NEW_DAYS = 14
export const isNewTemplate = (tpl: Pick<Template, "published_at">, now = Date.now()) =>
  !!tpl.published_at && now - Date.parse(tpl.published_at) < NEW_DAYS * DAY_MS

/** Şablon sayısı bunu aşınca arama ve kategori çipleri görünür; azken araç çubuğu gizli (SGT Y5). */
export const TEMPLATE_TOOLBAR_ABOVE = 6

/** Kartta en çok bu kadar yetenek çipi; fazlası "+N". */
export const TEMPLATE_CARD_SKILLS = 4

/** Vitrinde görünen şablonlar: `listed: false` yalnızca seçim ızgarasından gizler (SGT Y1; yanıt süzülmez). */
export const listedTemplates = (templates: Template[]) => templates.filter((x) => x.listed !== false)

/**
 * Şablonun önerdiği bağlı sistemler (skill × MCP kartı): kartın hazırlık ipucu, ürün adıyla ("Jira"). Aynı satıcının
 * kartları birbirinin seçeneği: satıcı başına ilk kartın adı (panelin hazırlık listesi ayrı kuralla, template-readiness).
 */
export const recommendedSystems = (tpl: Template, cards: McpCard[]) => {
  const skills = new Set(tpl.definition.skills ?? [])
  const byVendor = new Map<string, string>()
  for (const c of cards.filter((x) => x.skills?.some((s) => skills.has(s))))
    if (!byVendor.has(c.vendor || c.name)) byVendor.set(c.vendor || c.name, c.name)
  return [...byVendor.values()]
}
