/** Koruma değer kümelerinin etiketleri ve tonları (KS): üretilen kümeye anahtarlı (S18); renk tek başına anlam taşımaz. */
import type { StatusTone } from "@/components/shared/status-badge"
import {
  categoryValues,
  entityActionValues,
  findingKindValues,
  modeValues,
  outcomeValues,
  ruleActionValues,
  sideValues,
} from "@/lib/api-types.gen"
import { enumMap } from "@/lib/enum-map"
import { k } from "@/lib/i18n"
import { lookup } from "@/lib/lookup"
import type { GuardPackEntity, GuardTopic } from "./types"

type FindingKind = (typeof findingKindValues)[number]

export const CATEGORY = enumMap(categoryValues)<string>({
  threat: k("Tehdit / şiddet"),
  hate: k("Nefret / ayrımcılık"),
  insult: k("Hakaret / küfür"),
  sexual: k("Cinsel içerik"),
  self_harm: k("Kendine zarar"),
  special_category: k("Özel nitelikli veri (sağlık, din…)"),
  prompt_attack: k("Talimat saldırısı"),
})

export const RULE_ACTION = enumMap(ruleActionValues)<string>({
  off: k("Kapalı"),
  flag: k("İşaretle"),
  block: k("Engelle"),
})

export const ENTITY_ACTION = enumMap(entityActionValues)<string>({
  mask: k("Maskele"),
  block: k("Engelle"),
})

/** Kip rozeti: izle kipinde hiçbir şey uygulanmaz (taban hariç), uygula kipinde kurallar uygulanır. */
export const MODE = enumMap(modeValues)<{ label: string; tone: StatusTone }>({
  monitor: { label: k("İzle"), tone: "warning" },
  enforce: { label: k("Uygula"), tone: "success" },
})

export const SIDE = enumMap(sideValues)<string>({
  input: k("Kullanıcı mesajı"),
  output: k("Asistan cevabı"),
})

export const OUTCOME = enumMap(outcomeValues)<{ label: string; tone: StatusTone }>({
  passed: { label: k("Geçti"), tone: "neutral" },
  flagged: { label: k("İşaretlendi"), tone: "warning" },
  masked: { label: k("Maskelendi"), tone: "neutral" },
  blocked: { label: k("Engellendi"), tone: "danger" },
  would_mask: { label: k("Uygulansaydı: maskelenirdi"), tone: "warning" },
  would_block: { label: k("Uygulansaydı: engellenirdi"), tone: "warning" },
  unchecked: { label: k("Denetlenmedi"), tone: "neutral" },
})

export const FINDING_KIND = enumMap(findingKindValues)<string>({
  category: k("İçerik kategorisi"),
  entity: k("Kişisel veri"),
  custom: k("Kelime / kalıp kuralı"),
  topic: k("Yasak konu"),
})

/** Bulgunun / etkinlik satırının okunur adı: kategori etiketi, paketteki varlık adı, konu adı ya da kuralın kendi
 * etiketi. Bilinmeyen ad olduğu gibi (yeni sunucu değeri). Çeviri anahtarı ya da düz metin döner; `t()` ile gösterilir. */
export function findingName(
  kind: FindingKind,
  rule: string,
  ctx: { entities: readonly GuardPackEntity[]; topics: readonly GuardTopic[] }
): string {
  switch (kind) {
    case "category":
      return lookup(CATEGORY, rule) ?? rule
    case "entity":
      return ctx.entities.find((e) => e.label === rule || e.slug === rule)?.name ?? rule
    case "topic":
      return ctx.topics.find((x) => x.id === rule)?.label ?? rule
    default:
      return rule
  }
}
