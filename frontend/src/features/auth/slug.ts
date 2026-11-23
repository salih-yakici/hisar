/** Kurum adından kısa ad önerisi. Kısa ad = Keycloak organizasyon adı, değişmez (docs/03). */
import { lowerTr } from "@/lib/format"

export const SLUG_PATTERN = /^[a-z][a-z0-9-]{2,30}$/

const TR: Record<string, string> = { ç: "c", ğ: "g", ı: "i", İ: "i", ö: "o", ş: "s", ü: "u", â: "a", î: "i", û: "u" }

export function suggestSlug(companyName: string): string {
  const ascii = [...lowerTr(companyName)].map((c) => TR[c] ?? c).join("")
  const slug = ascii
    .normalize("NFKD")
    .replace(/[̀-ͯ]/g, "")
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .replace(/^[0-9-]+/, "")
    .slice(0, 31)
    .replace(/-+$/, "")
  return slug
}
