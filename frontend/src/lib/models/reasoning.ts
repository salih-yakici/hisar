/**
 * Düşünme seviyesi (RE, ADR-026 eki): seçenekler modelin yeteneğinden (`GET /models` `reasoning`, kaynağı
 * `infra/models.toml`); yeteneği olmayan modelde alan görünmez. Boş seçim (`""`) modele gönderilmez, sunucu
 * varsayılanı (`reasoning.default`) uygulanır. Temizleme kuralı arka ucun `inference.contract.clean_reasoning`
 * aynasıdır: listede olmayan seviye gönderilmez.
 */
import { z } from "zod"

import { type components, reasoningEffortValues } from "@/lib/api-types.gen"
import { enumMap } from "@/lib/enum-map"
import { k } from "@/lib/i18n"
import type { AvailableModel } from "@/lib/models/api"

export type ReasoningEffort = components["schemas"]["ReasoningEffort"]
export type ReasoningSpec = components["schemas"]["ReasoningOut"]
/** Formdaki seçim: `""` = model varsayılanı (gönderilmez). */
type ReasoningChoice = ReasoningEffort | ""

export const reasoningField = z.union([z.enum(reasoningEffortValues), z.literal("")])

/** Seviye → etiket (RE-ekler §2). */
export const REASONING = enumMap(reasoningEffortValues)<string>({
  none: k("Kapalı"),
  minimal: k("En az"),
  low: k("Düşük"),
  medium: k("Orta"),
  high: k("Yüksek"),
  xhigh: k("Çok yüksek"),
  max: k("En yüksek"),
})

/** Sunucunun alanlı 422'si (`issue: unsupported`) alanın altında bu metinle görünür. */
export const REASONING_UNSUPPORTED = k("Bu model bu düşünme seviyesini desteklemiyor")

/** Genel sohbetin modeli bu rol (backend `GENERAL_ROLE`); seviye bu rolün modelinin listesinden. */
export const GENERAL_ASSISTANT_ROLE = "strong"

/** Rolün yeteneği: liste yüklenmediyse `undefined` (bilinmiyor), yeteneği yoksa `null` (alan görünmez). */
export function reasoningSpecFor(
  models: readonly AvailableModel[] | undefined,
  role: AvailableModel["role"]
): ReasoningSpec | null | undefined {
  if (!models) return undefined
  return models.find((m) => m.role === role)?.reasoning ?? null
}

/** Modele gidecek değer: boş ya da listede olmayan → `null` (gönderilmez). Yetenek bilinmiyorsa (`undefined`, liste
 * yüklenmedi) dolu değer olduğu gibi gider, arka uç denetler. */
export function reasoningOf(value: ReasoningChoice, spec: ReasoningSpec | null | undefined): ReasoningEffort | null {
  if (value === "") return null
  if (spec === undefined) return value
  return spec?.levels.includes(value) ? value : null
}

/**
 * Model değişince seçimin yeni değeri: yeni modelin listesindeki seçim kalır; yeteneği yoksa boşalır. Listede
 * olmayan seçim asistanda yeni modelin ön değerine (`suggested`) döner, seste boşalır (ses Kapalı başlar, K1).
 * `new`: henüz kaydedilmemiş asistanın ana seçimi; boş seçim de ön değeri alır (K1).
 */
export function reasoningForModel(
  value: ReasoningChoice,
  spec: ReasoningSpec | null,
  mode: "new" | "saved" | "voice"
): ReasoningChoice {
  if (!spec) return ""
  if (value !== "" && spec.levels.includes(value)) return value
  if (mode === "voice" || (mode === "saved" && value === "")) return ""
  return spec.suggested
}
