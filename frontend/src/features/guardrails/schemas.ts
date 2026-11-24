/** Koruma kuralları formu: sunucu yanıtı ↔ kaydetme gövdesi, kural doğrulaması (sunucuyla aynı kurallar). */
import { guardrailCustomRuleIOActionValues } from "@/lib/api-types.gen"
import { enumMap } from "@/lib/enum-map"
import { k } from "@/lib/i18n"
import type { CustomRule, Guardrails, GuardrailsInput } from "@/features/guardrails/types"

export const ACTION_LABELS = enumMap(guardrailCustomRuleIOActionValues)<string>({
  MASK: k("Maskele"),
  BLOCK: k("Engelle"),
})

export function toInput(g: Guardrails): GuardrailsInput {
  return {
    enabled: g.enabled,
    scan_output: g.scan_output,
    scan_documents: g.scan_documents,
    entities: Object.fromEntries(g.entities.map((e) => [e.slug, { enabled: e.enabled, action: e.action }])),
    custom: g.custom.map((c) => ({ ...c })),
  }
}

export function sameInput(a: GuardrailsInput, b: GuardrailsInput): boolean {
  return JSON.stringify(normalize(a)) === JSON.stringify(normalize(b))
}

function normalize(i: GuardrailsInput) {
  const entities = Object.fromEntries(Object.entries(i.entities ?? {}).sort(([x], [y]) => x.localeCompare(y)))
  return { ...i, entities }
}

const squash = (s: string) => s.trim().split(/\s+/).filter(Boolean).join(" ")

/** Kuralı sadeleştirir ve doğrular; hata varsa ileti (çeviri anahtarı) döner. */
export function checkRule(rule: CustomRule, existing: CustomRule[]): { rule: CustomRule } | { error: string } {
  const label = squash(rule.label)
  const value = squash(rule.value)
  if (label.length < 2 || label.length > 24 || !/[\p{L}\p{N}]/u.test(label)) {
    return { error: k("Etiket 2–24 karakter olmalı ve harf ya da rakam içermeli.") }
  }
  if (rule.kind === "keyword") {
    if (value.length < 2 || value.length > 80) return { error: k("Kelime ya da ifade 2–80 karakter olmalı.") }
    if (value.includes("*")) return { error: k("Kelime * içeremez.") }
  } else {
    if (value.length < 3 || value.length > 40) return { error: k("Kalıp 3–40 karakter olmalı.") }
    if (!/[#?]/.test(value)) return { error: k("Kalıpta en az bir # (rakam) ya da ? (harf) olmalı.") }
  }
  const dup = existing.some(
    (c) => c.kind === rule.kind && c.value.toLocaleLowerCase("tr") === value.toLocaleLowerCase("tr")
  )
  if (dup) return { error: k("Bu kural zaten ekli.") }
  return { rule: { ...rule, label, value } }
}

/** Kalıbın örnek eşleşmesi: # → 7, ? → A ("PRJ-####" → "PRJ-7777"). */
export function templateExample(template: string): string {
  return template.replaceAll("#", "7").replaceAll("?", "A")
}
