/** Koruma kurallarının saf yardımcıları (KS): taban kilidi, yeni profilin kuralları, "uygulanacak" özeti, Dene sonucu
 * ve Etkinlik toplamları. Birleştirme kuralı sunucuyla aynı (`modules/guard/domain/floor.py`): taban hiçbir profilde
 * gevşetilemez; kategori ve konu kapalı < işaretle < yönlendir < engelle, varlık kapalı < maskele < engelle. */
import { entityActionValues, outcomeValues, ruleActionValues, sideValues } from "@/lib/api-types.gen"
import { enumMap } from "@/lib/enum-map"
import { lowerLocale } from "@/lib/format"
import type {
  Category,
  EntityAction,
  GuardActivityRow,
  GuardCheck,
  GuardEntityRule,
  GuardPackEntity,
  GuardPolicy,
  GuardRules,
  RuleAction,
  Side,
} from "./types"

const RULE_RANK = enumMap(ruleActionValues)<number>({ off: 0, flag: 1, redirect: 2, block: 3 })
const ENTITY_RANK = enumMap(entityActionValues)<number>({ mask: 1, block: 2 })

/** Tarafın kural alanı (kullanıcı mesajı → `input`, asistan cevabı → `output`). */
export const SIDE_KEY = enumMap(sideValues)<"input" | "output">({ input: "input", output: "output" })

export const ruleAtLeast = (a: RuleAction, min: RuleAction) => RULE_RANK[a] >= RULE_RANK[min]
export const entityAtLeast = (a: EntityAction, min: EntityAction) => ENTITY_RANK[a] >= ENTITY_RANK[min]
export const strongerRule = (a: RuleAction, b: RuleAction): RuleAction => (ruleAtLeast(a, b) ? a : b)
export const strongerEntity = (a: EntityAction, b: EntityAction): EntityAction => (entityAtLeast(a, b) ? a : b)

/** Kategorinin o taraftaki eylemi (yoksa kapalı). */
export const categoryAction = (rules: GuardRules | undefined, side: Side, category: Category): RuleAction =>
  rules?.[SIDE_KEY[side]]?.[category] ?? "off"

/** Tabanda açık varlığın eylemi; tabanda yoksa ya da kapalıysa null. */
export function floorEntity(floor: GuardRules | undefined, slug: string): EntityAction | null {
  const rule = floor?.entities?.[slug]
  return rule?.enabled ? rule.action : null
}

/** Paketteki varlığın kuraldaki değeri; kuralda yoksa paketin varsayılanı. */
export const entityRule = (rules: GuardRules, e: GuardPackEntity): GuardEntityRule =>
  rules.entities?.[e.slug] ?? { enabled: e.default_enabled, action: e.default_action }

/** Yeni profilin kuralları: KVKK paketinin varsayılanları, kategoriler kapalı, konu ve özel kural yok. */
export function newRules(pack: GuardPackEntity[]): GuardRules {
  return {
    input: {},
    output: {},
    entities: Object.fromEntries(pack.map((e) => [e.slug, { enabled: e.default_enabled, action: e.default_action }])),
    custom: [],
    topics: [],
    scan_output: false,
    scan_documents: true,
  }
}

/** Boş taban (kayıtlı taban yoksa). */
export const EMPTY_FLOOR: GuardRules = {
  input: {},
  output: {},
  entities: {},
  custom: [],
  topics: [],
  scan_output: false,
}

/** Uygulanacak kural sayıları: uygula kipinde taban ∪ profil, izle kipinde yalnızca taban. */
export interface AppliedSummary {
  block: number
  flag: number
  mask: number
}

const RULE_BUCKET = enumMap(ruleActionValues)<keyof AppliedSummary | null>({
  off: null,
  flag: "flag",
  redirect: "flag",
  block: "block",
})
const ENTITY_BUCKET = enumMap(entityActionValues)<keyof AppliedSummary>({ mask: "mask", block: "block" })

function count(rules: GuardRules, into: AppliedSummary) {
  const rule = (a: RuleAction) => {
    const b = RULE_BUCKET[a]
    if (b) into[b] += 1
  }
  for (const side of sideValues) Object.values(rules[SIDE_KEY[side]] ?? {}).forEach(rule)
  for (const e of Object.values(rules.entities ?? {})) if (e.enabled) into[ENTITY_BUCKET[e.action]] += 1
  for (const c of rules.custom ?? []) into[ENTITY_BUCKET[c.action]] += 1
  for (const topic of rules.topics ?? []) rule(topic.action)
}

/** Taban ve profil ayrı sayılır; aynı kural iki yerdeyse güçlüsü uygulanır, sayı yaklaşık değil üst sınırdır. Özet
 * metni için yeterli; asıl birleştirme sunucuda. */
export function appliedSummary(policy: GuardPolicy, floor: GuardRules): AppliedSummary {
  const sum: AppliedSummary = { block: 0, flag: 0, mask: 0 }
  count(floor, sum)
  if (policy.mode === "enforce" && policy.rules) count(withoutFloorDuplicates(policy.rules, floor), sum)
  return sum
}

/** Profilin tabanla aynı ya da daha zayıf kurallarını çıkarır (özet iki kez saymasın). */
function withoutFloorDuplicates(rules: GuardRules, floor: GuardRules): GuardRules {
  // Dönüş tipi üretilen alandan: kategori eylemi kümesi (Yönlendir'siz) sunucunun şemasıyla aynı kalır
  const side = (s: Side): GuardRules["input"] =>
    Object.fromEntries(
      Object.entries(rules[SIDE_KEY[s]] ?? {}).filter(([c, a]) => {
        const f = floor[SIDE_KEY[s]]?.[c]
        return !f || f === "off" || RULE_RANK[a] > RULE_RANK[f]
      })
    )
  const entities = Object.fromEntries(
    Object.entries(rules.entities ?? {}).filter(([slug, r]) => {
      const f = floorEntity(floor, slug)
      return !f || (r.enabled && ENTITY_RANK[r.action] > ENTITY_RANK[f])
    })
  )
  return { ...rules, input: side("input"), output: side("output"), entities }
}

/** Sonuç güvenliği düşürür mü (maske tek başına düşürmez). */
const UNSAFE = enumMap(outcomeValues)<boolean>({
  passed: false,
  flagged: true,
  masked: false,
  blocked: true,
  redirected: true,
  would_mask: false,
  would_block: true,
  would_redirect: true,
  unchecked: false,
})

/** Dene sonucu güvenli mi: kategori ya da konu tespit edildiyse veya engel kuralı eşleştiyse (izle kipinde
 * "uygulansaydı engellenirdi" dahil) değil; maske tek başına güvenliği düşürmez (docs/03 › `safe`). */
export const isSafe = (r: GuardCheck) => r.verdict !== "block" && !r.findings.some((f) => UNSAFE[f.outcome])

/** İzle kipinde uygulansaydı engellenir miydi. */
export const wouldBlock = (r: GuardCheck) => r.findings.some((f) => f.outcome === "would_block")

/** Etkinlik toplamları (yalnızca sayı). */
export interface ActivityTotals {
  blocked: number
  flagged: number
  masked: number
  redirected: number
  would: number
  unchecked: number
}

/** Etkinlik sonucunun toplam kutusu (geçen sayılmaz). */
const BUCKET = enumMap(outcomeValues)<keyof ActivityTotals | null>({
  passed: null,
  flagged: "flagged",
  masked: "masked",
  blocked: "blocked",
  redirected: "redirected",
  would_mask: "would",
  would_block: "would",
  would_redirect: "would",
  unchecked: "unchecked",
})
const bucket = (outcome: GuardActivityRow["outcome"]) => BUCKET[outcome]

const emptyTotals = (): ActivityTotals => ({
  blocked: 0,
  flagged: 0,
  masked: 0,
  redirected: 0,
  would: 0,
  unchecked: 0,
})

export function activityTotals(rows: GuardActivityRow[]): ActivityTotals {
  const sum = emptyTotals()
  for (const r of rows) {
    const b = bucket(r.outcome)
    if (b) sum[b] += r.count
  }
  return sum
}

/** Profil ve kural başına satır (gün, taraf ve kaynak toplanır); en çok sayılan üstte. */
export interface ActivityLine extends ActivityTotals {
  key: string
  profileId: string
  kind: GuardActivityRow["rule_kind"]
  rule: string
}

export function activityLines(rows: GuardActivityRow[]): ActivityLine[] {
  const lines = new Map<string, ActivityLine>()
  for (const r of rows) {
    const b = bucket(r.outcome)
    if (!b) continue
    const key = `${r.profile_id}|${r.rule_kind}|${r.rule}`
    const line = lines.get(key) ?? { key, profileId: r.profile_id, kind: r.rule_kind, rule: r.rule, ...emptyTotals() }
    line[b] += r.count
    lines.set(key, line)
  }
  const total = (l: ActivityLine) => l.blocked + l.flagged + l.masked + l.redirected + l.would + l.unchecked
  return [...lines.values()].sort((a, b) => total(b) - total(a))
}

/** Yeni yasak konunun kimliği (sunucu kalıbı `[a-z0-9][a-z0-9_-]{0,39}`). */
export const newTopicId = () => `t-${crypto.randomUUID().slice(0, 8)}`

/** Profil adı "Kurum varsayılanı" etiketiyle aynı mı (göçün kurduğu varsayılan profil bu adla gelir): aynıysa etiket
 * ikinci kez yazılmaz. `label` seçili dildeki etiket. */
export const sameAsDefaultLabel = (name: string, label: string) => lowerLocale(name.trim()) === lowerLocale(label)
