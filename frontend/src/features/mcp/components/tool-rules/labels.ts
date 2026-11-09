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
