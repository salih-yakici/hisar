/** Kurum kuralı etiketleri (ADR-049): etki, koşul işleci, kanal. */
import { k } from "@/lib/i18n"
import type { RuleChannel, ToolRuleCondition, ToolRuleInput } from "../../types"

export type Effect = ToolRuleInput["effect"]
export type Op = ToolRuleCondition["op"]
export const EFFECTS: Record<Effect, { label: string; tone: "success" | "warning" | "danger" }> = {
  deny: { label: k("Engelle"), tone: "danger" },
  approve: { label: k("Onay iste"), tone: "warning" },
  allow: { label: k("İzin ver (istisna)"), tone: "success" },
  auto: { label: k("Görevde kendisi yapsın"), tone: "success" },
  second: { label: k("İkinci kişi onaylar"), tone: "warning" },
}
export const OPS: Record<Op, string> = {
  eq: k("eşittir"),
  neq: k("eşit değil"),
  contains: k("içerir"),
  not_contains: k("içermez"),
  starts_with: k("ile başlar"),
  in: k("şunlardan biri"),
  not_in: k("şunlardan biri değil"),
  lte: k("en çok (≤)"),
  gte: k("en az (≥)"),
  exists: k("dolu"),
  missing: k("boş ya da yok"),
  matches: k("düzenli ifadeye uyar"),
}
export const NO_VALUE: Op[] = ["exists", "missing"]
export const CHANNELS: Record<RuleChannel, string> = {
  portal: k("Portal sohbeti"),
  api: k("API"),
  embed: k("Gömülü pencere"),
  preview: k("Önizleme"),
  eval: k("Değerlendirme"),
  task: k("Otonom görev"),
  voice: k("Sesli görüşme"),
}
export const ALL = "*"
export const valueText = (v: ToolRuleCondition["value"]) => (Array.isArray(v) ? v.join(", ") : (v ?? ""))

const SCHEMA_DEPTH = 3 // koşul alanı önerisinde en çok iç içe düzey

/** Girdi şemasındaki alanlar (iç içe olanlar noktayla): koşul alanına öneri. */
export function schemaFields(schema: unknown, prefix = "", depth = 0): string[] {
  const props = (schema as { properties?: Record<string, unknown> } | null)?.properties
  if (!props || typeof props !== "object" || depth > SCHEMA_DEPTH) return []
  return Object.entries(props).flatMap(([name, sub]) => [
    prefix + name,
    ...schemaFields(sub, `${prefix}${name}.`, depth + 1),
  ])
}

/** "en çok / en az" koşulunda değer sayı olmalı (ondalık virgül kabul). */
export const badNumber = (c: ToolRuleCondition) =>
  (c.op === "lte" || c.op === "gte") && Number.isNaN(Number(String(c.value ?? "").replace(",", ".")))

/** Koşul eksik ya da hatalı mı: alan boş, değer isteyen işleçte değer boş, sayı isteyen işleçte sayı değil. */
export const conditionInvalid = (c: ToolRuleCondition) =>
  !c.field.trim() || (!NO_VALUE.includes(c.op) && !String(c.value ?? "").trim()) || badNumber(c)
