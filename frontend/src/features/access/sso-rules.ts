/** SSO kuralı düzenleyicisinin saf kuralları (YT3 K5; backend `domain/sso_groups.py` `clean_rules` ile hizalı). */
import { k } from "@/lib/i18n"
import type { SsoRule } from "./types"

/** Öznitelik adı ve değer 1–200 karakter (docs/03). */
export const SSO_TEXT_MAX = 200

/** Baş / son boşluk atılır; tamamen boş koşul ve koşulsuz kural düşer (boş satır kaydı engellemesin). */
export function cleanRules(rules: SsoRule[]): SsoRule[] {
  return rules
    .map((r) => ({
      conditions: r.conditions
        .map((c) => ({ claim: c.claim.trim(), value: c.value.trim() }))
        .filter((c) => c.claim || c.value),
    }))
    .filter((r) => r.conditions.length > 0)
}

/** Karşılaştırma anahtarı: sıra önemsiz (kurallar VEYA, koşullar VE). */
export function rulesKey(rules: SsoRule[]): string {
  return rules
    .map((r) =>
      r.conditions
        .map((c) => `${c.claim}\u0000${c.value}`)
        .sort()
        .join("\u0001")
    )
    .sort()
    .join("\u0002")
}

/** Kaydı engelleyen sorun (çeviri anahtarı) ya da null; sınırlar sunucudan. */
export function ruleProblem(rules: SsoRule[], maxRules: number, maxConditions: number): string | null {
  const cleaned = cleanRules(rules)
  if (cleaned.some((r) => r.conditions.some((c) => !c.claim || !c.value)))
    return k("Her koşulda hem öznitelik hem değer olmalı.")
  if (cleaned.length > maxRules) return k("Kural sayısı kurumun sınırını aşıyor; bazı kuralları sil.")
  if (cleaned.some((r) => r.conditions.length > maxConditions))
    return k("Bir kuraldaki koşul sayısı kurumun sınırını aşıyor.")
  return null
}
