/** Koruma formları (KS): profil, taban ve Dene şemaları; özel kural doğrulaması (sunucuyla aynı biçim kuralları,
 * `backend/modules/guard/contract/rules.py`, `backend/modules/guard/domain/policy.py`). Kısıt kaynaklı sınırlar
 * kurumdan (`useTenantLimits`). */
import { z } from "zod"

import {
  guardCustomRuleIOKindValues,
  guardrailCustomRuleIOActionValues,
  modeValues,
  sideValues,
} from "@/lib/api-types.gen"
import { enumMap } from "@/lib/enum-map"
import { limitError } from "@/lib/form-errors"
import { k, translate } from "@/lib/i18n"
import { formatNumber } from "@/lib/format"
import type { TenantLimits } from "@/lib/tenant-limits/defaults"
import type { Guardrails, GuardrailsInput, GuardRules } from "@/features/guardrails/types"

/** Biçim sınırları (kısıt değil; sunucuyla aynı, `domain/policy.py`). */
export const NAME_MAX = 60
export const REFUSAL_MAX = 500
export const TOPIC_LABEL = { min: 2, max: 60 } as const
export const TOPIC_TEXT = { min: 10, max: 500 } as const

/** Kural listesi kısıtları: özel kural (`guardrail_rules_per_tenant`) ve yasak konu (`guard_topics_per_profile`). */
const rulesFieldFor = (limits: TenantLimits) =>
  z.custom<GuardRules>().superRefine((r, ctx) => {
    const rules = limits.guardrail_rules_per_tenant
    if ((r.custom?.length ?? 0) > rules)
      ctx.addIssue({
        code: "custom",
        path: ["custom"],
        message: translate(k("En fazla {{max}} kelime / kalıp kuralı."), { max: formatNumber(rules) }),
      })
    const topics = limits.guard_topics_per_profile
    if ((r.topics?.length ?? 0) > topics)
      ctx.addIssue({
        code: "custom",
        path: ["topics"],
        message: translate(k("En fazla {{max}} yasak konu."), { max: formatNumber(topics) }),
      })
  })

/** Profil düzenleyici: ad, kip, ret cümlesi ve kurallar. */
export const profileSchemaFor = (limits: TenantLimits) =>
  z.object({
    name: z
      .string()
      .trim()
      .min(1, k("Profile bir ad ver."))
      .max(NAME_MAX, limitError(k("Ad en fazla {{max}} karakter."), NAME_MAX)),
    mode: z.enum(modeValues),
    refusal: z
      .string()
      .trim()
      .max(REFUSAL_MAX, limitError(k("Ret cümlesi en fazla {{max}} karakter."), REFUSAL_MAX)),
    rules: rulesFieldFor(limits),
  })
export type ProfileValues = z.infer<ReturnType<typeof profileSchemaFor>>

/** Taban: yalnızca kurallar. */
export const floorSchemaFor = (limits: TenantLimits) => z.object({ rules: rulesFieldFor(limits) })
export type FloorValues = z.infer<ReturnType<typeof floorSchemaFor>>

/** Dene: metin, taraf ve hedef (`""` kurum varsayılanı, profil kimliği ya da düzenlenen taslak). */
export const trySchemaFor = (limits: TenantLimits) =>
  z.object({
    text: z
      .string()
      .trim()
      .min(1, k("Denetlenecek metni yaz."))
      .max(
        limits.guard_check_max_chars,
        limitError(k("Metin en fazla {{max}} karakter olabilir."), limits.guard_check_max_chars)
      ),
    side: z.enum(sideValues),
    profile: z.string(),
  })
export type TryValues = z.infer<ReturnType<typeof trySchemaFor>>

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
   * (`backend/modules/guard/contract/rules.py` `KEYWORD_MIN, KEYWORD_MAX`, `PATTERN_MIN, PATTERN_MAX`) */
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
export const RULE_KINDS = guardCustomRuleIOKindValues

export const RULE_KIND = enumMap(guardCustomRuleIOKindValues)<RuleKindRow>({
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

/** Kuralın biçim alanları (eski ve yeni koruma kuralı aynı). */
type RuleShape = { kind: (typeof RULE_KINDS)[number]; label: string; value: string }

/** Kuralı sadeleştirir ve doğrular; hata varsa ileti döner. */
export function checkRule<R extends RuleShape>(rule: R, existing: readonly R[]): { rule: R } | { error: RuleError } {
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
