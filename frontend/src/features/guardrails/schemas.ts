/** Koruma kuralları formu: sunucu yanıtı ↔ kaydetme gövdesi, kural doğrulaması (sunucuyla aynı kurallar). */
import { guardrailCustomRuleIOActionValues, guardrailCustomRuleIOKindValues } from "@/lib/api-types.gen"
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

/** Doğrulama iletisi: çeviri anahtarı ve yer tutucu değerleri (gösterirken `t(key, values)`). */
export type RuleError = { key: string; values?: { min: number; max: number } }

/** Özel kural türünün satırı: metinler çeviri anahtarı; değer sınırı ve doğrulaması sunucuyla aynı. */
type RuleKindRow = {
  /** Tür düğmesi */
  button: string
  /** Kural listesindeki rozet */
  badge: string
  valueLabel: string
  labelPlaceholder: string
  valuePlaceholder: string
  /** Değer alanı yardımı; `{{example}}` varsa `example` doldurur */
  help: string
  example?: (value: string) => string
  /** Değer uzunluğu sınırları: biçim kuralı, kısıt değil; sunucuyla aynı
   * (`backend/modules/platform/contract/guardrails.py` `KEYWORD_MIN, KEYWORD_MAX`, `PATTERN_MIN, PATTERN_MAX`) */
  minLength: number
  maxLength: number
  mono: boolean
  /** Sadeleştirilmiş değerin hatası ya da null */
  check: (value: string, row: { minLength: number; maxLength: number }) => RuleError | null
}

/** Uzunluk sınırı dışındaysa satırın sınırlarıyla ileti. */
const lengthError = (value: string, row: { minLength: number; maxLength: number }, key: string): RuleError | null =>
  value.length < row.minLength || value.length > row.maxLength
    ? { key, values: { min: row.minLength, max: row.maxLength } }
    : null

/** Özel kural türleri: üretilen küme, sıra üretilen sıra. Yeni tür `RULE_KIND` satırı ister. */
export const RULE_KINDS = guardrailCustomRuleIOKindValues

export const RULE_KIND = enumMap(guardrailCustomRuleIOKindValues)<RuleKindRow>({
  keyword: {
    button: k("Kelime / ifade"),
    badge: k("Kelime"),
    valueLabel: k("Kelime ya da ifade"),
    labelPlaceholder: k("Gizli proje"),
    valuePlaceholder: k("Proje Kartal"),
    help: k("Büyük/küçük harf fark etmez; geçtiği her yerde yakalanır."),
    minLength: 2,
    maxLength: 80,
    mono: false,
    check: (value, row) =>
      lengthError(value, row, k("Kelime ya da ifade {{min}}–{{max}} karakter olmalı.")) ??
      (value.includes("*") ? { key: k("Kelime * içeremez.") } : null),
  },
  pattern: {
    button: k("Kalıp"),
    badge: k("Kalıp"),
    valueLabel: k("Kalıp"),
    labelPlaceholder: k("Müşteri kodu"),
    valuePlaceholder: k("MÜŞ-####"),
    help: k("# rakam, ? harf. Örnek: {{example}}"),
    example: (value) => (value ? `${value} → ${templateExample(value)}` : "MÜŞ-#### → MÜŞ-7777"),
    minLength: 3,
    maxLength: 40,
    mono: true,
    check: (value, row) =>
      lengthError(value, row, k("Kalıp {{min}}–{{max}} karakter olmalı.")) ??
      (/[#?]/.test(value) ? null : { key: k("Kalıpta en az bir # (rakam) ya da ? (harf) olmalı.") }),
  },
})

/** Kuralı sadeleştirir ve doğrular; hata varsa ileti döner. */
export function checkRule(rule: CustomRule, existing: CustomRule[]): { rule: CustomRule } | { error: RuleError } {
  const label = squash(rule.label)
  const value = squash(rule.value)
  if (label.length < 2 || label.length > 24 || !/[\p{L}\p{N}]/u.test(label)) {
    return { error: { key: k("Etiket 2–24 karakter olmalı ve harf ya da rakam içermeli.") } }
  }
  const row = RULE_KIND[rule.kind]
  const error = row.check(value, row)
  if (error) return { error }
  const dup = existing.some(
    (c) => c.kind === rule.kind && c.value.toLocaleLowerCase("tr") === value.toLocaleLowerCase("tr")
  )
  if (dup) return { error: { key: k("Bu kural zaten ekli.") } }
  return { rule: { ...rule, label, value } }
}

/** Kalıbın örnek eşleşmesi: # → 7, ? → A ("PRJ-####" → "PRJ-7777"). */
export function templateExample(template: string): string {
  return template.replaceAll("#", "7").replaceAll("?", "A")
}
