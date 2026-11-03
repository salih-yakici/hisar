/**
 * Bağlı sistem araçlarının okunur adları (adım, onay kartı), katalogdan (`GET /mcp/tool-labels`, ADR-023 eki).
 * Metinler katalogda {tr, en}; seçili dil yoksa Türkçe. Sıra: kart etiketi → sunucunun verdiği ad (MCP title) → ham ad.
 * Etiketler uygulama açılınca bir kez yüklenir (`useToolLabels`, lib/chat/hooks; kabukta); yüklenmeden önce de ekran
 * çalışır (ham ad).
 */
import type { components } from "@/lib/api-types.gen"
import { currentLanguage } from "@/lib/i18n"

export type ToolLabels = components["schemas"]["ToolLabelsOut"]
type LabelText = components["schemas"]["LabelTextOut"]

let labels: ToolLabels | null = null

/** Yüklenen etiketler (sorgu) ya da test verisi. */
export function setToolLabels(value: ToolLabels | null): void {
  labels = value
}

const pick = (text: LabelText) => (currentLanguage() === "en" ? (text.en ?? text.tr) : text.tr)

/** `mcp:<bağlantı>/<araç>` → (bağlantı, araç). */
export function splitTool(step: string): { system: string; tool: string } {
  const rest = step.startsWith("mcp:") ? step.slice(4) : step
  const cut = rest.lastIndexOf("/")
  return cut < 0 ? { system: "", tool: rest } : { system: rest.slice(0, cut), tool: rest.slice(cut + 1) }
}

function host(value: string): string {
  try {
    return new URL(value).host || value
  } catch {
    return value
  }
}

/** Kart etiketinden okunur ad; yoksa sunucunun verdiği ad; o da yoksa null (çağıran ham adı gösterir). */
export function toolText(
  tool: string,
  args: Record<string, unknown>,
  form: "done" | "act",
  catalog?: string | null,
  title?: string | null
): string | null {
  const label = catalog ? labels?.cards[catalog]?.tools[tool] : undefined
  if (label) {
    const text = pick(label[form])
    if (!label.arg) return text
    const raw = args[label.arg]
    if (typeof raw === "string" && raw.trim()) {
      const value = label.arg === "url" ? host(raw) : raw.trim().slice(0, 80)
      return text.replaceAll("{{value}}", value)
    }
  }
  return title?.trim() || null
}

/** Alanın okunur adı: kartın kendi alanı, yoksa ortak alan; bilinmeyende null (ham ad). */
export function fieldLabel(name: string, catalog?: string | null): string | null {
  const text = (catalog ? labels?.cards[catalog]?.fields[name] : undefined) ?? labels?.fields[name]
  return text ? pick(text) : null
}

export const isTechnicalField = (name: string) => labels?.technical.includes(name) ?? false

/** Onay kartında öne alınan ve biçimli çizilen alanlar (her sistemde aynı adlar). */
export const HEADLINE_FIELDS = ["summary", "title"]
export const RICH_FIELDS = ["description", "body", "commentBody", "comment", "content"]
