/** Kurum kuralı etiketleri (ADR-049): etki, koşul işleci, kanal. */
import {
  ruleOutcomeValues,
  toolRuleConditionIOOpValues,
  toolRuleInChannelsValues,
  toolRuleInEffectValues,
} from "@/lib/api-types.gen"
import { enumMap, nonNullValues } from "@/lib/enum-map"
import { k } from "@/lib/i18n"
import { isRecord, oneOf } from "@/lib/lookup"
import type { ToolRuleCondition, ToolRuleInput } from "@/features/mcp/types"

export type Effect = ToolRuleInput["effect"]
export type Op = ToolRuleCondition["op"]
export const EFFECTS = enumMap(toolRuleInEffectValues)<{ label: string; tone: "success" | "warning" | "danger" }>({
  deny: { label: k("Engelle"), tone: "danger" },
  approve: { label: k("Onay iste"), tone: "warning" },
  allow: { label: k("İzin ver (istisna)"), tone: "success" },
  auto: { label: k("Görevde kendisi yapsın"), tone: "success" },
  second: { label: k("İkinci kişi onaylar"), tone: "warning" },
})
/** Adı bırakılan uca bağlı kurala ne oldu (ARC): uç kaydının ve silmenin yanıtında. */
export const RULE_OUTCOMES = enumMap(ruleOutcomeValues)<string>({
  moved: k("yeni ada taşındı"),
  disabled: k("kapatıldı"),
  unmatched: k("artık bu uçla eşleşmiyor"),
})
export const OPS = enumMap(toolRuleConditionIOOpValues)<string>({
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
})
export const NO_VALUE: Op[] = ["exists", "missing"]
export const CHANNELS = enumMap(toolRuleInChannelsValues)<string>({
  portal: k("Portal sohbeti"),
  api: k("API"),
  embed: k("Gömülü pencere"),
  preview: k("Önizleme"),
  eval: k("Değerlendirme"),
  task: k("Otonom görev"),
  voice: k("Sesli görüşme"),
})
/** Seçim listeleri, gösterim sırasıyla: işlem ve kanal üretilen değer kümesinin sırasıyla; sonuç EFFECTS satır
 * sırasıyla, her anahtar üretilen değer kümesinde denetlenir. */
export const OP_NAMES = nonNullValues(toolRuleConditionIOOpValues)
export const CHANNEL_NAMES = nonNullValues(toolRuleInChannelsValues)
const effectValues = nonNullValues(toolRuleInEffectValues)
export const EFFECT_NAMES = Object.keys(EFFECTS).filter((key): key is Effect => oneOf(effectValues, key))
export const ALL = "*"
export const valueText = (v: ToolRuleCondition["value"]) => (Array.isArray(v) ? v.join(", ") : (v ?? ""))

const SCHEMA_DEPTH = 3 // koşul alanı önerisinde en çok iç içe düzey

/** Girdi şemasındaki alanlar (iç içe olanlar noktayla): koşul alanına öneri. */
export function schemaFields(schema: unknown, prefix = "", depth = 0): string[] {
  const props = isRecord(schema) ? schema.properties : undefined
  if (!isRecord(props) || depth > SCHEMA_DEPTH) return []
  return Object.entries(props).flatMap(([name, sub]) => [
    prefix + name,
    ...schemaFields(sub, `${prefix}${name}.`, depth + 1),
  ])
}

/** "en çok / en az" koşulunda değer sayı olmalı (ondalık virgül kabul). */
export const badNumber = (c: ToolRuleCondition) =>
  (c.op === "lte" || c.op === "gte") && Number.isNaN(Number(String(c.value ?? "").replace(",", ".")))
