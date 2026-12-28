/** Ölçüt tablosu (IAK): iki koşunun değeri ve sunucunun kararı. Karar yoksa nedeni yazılır; hesap yapılmaz. */
import { useTranslation } from "react-i18next"
import { cn } from "cn"

import { StatusBadge, type StatusTone } from "@/components/shared/status-badge"
import { criterionValues, decisionValues, undecidedReasonValues } from "@/lib/api-types.gen"
import { enumMap } from "@/lib/enum-map"
import { formatNumber, formatPercent, formatSeconds } from "@/lib/format"
import { k } from "@/lib/i18n"
import type { EvalComparison, EvalCriterion } from "../types"

type Badge = { label: string; tone: StatusTone }

const NO_DECISION = k("Karar yok")
const UNCLEAR: Badge = { label: k("Fark belirsiz"), tone: "neutral" }
const TOO_SMALL: Badge = { label: k("Fark çok küçük"), tone: "neutral" }
const UNDECIDED: Badge = { label: NO_DECISION, tone: "neutral" }
const CHECKS = enumMap(decisionValues)<Badge>({
  better: { label: k("Yeni daha iyi"), tone: "success" },
  worse: { label: k("Yeni daha kötü"), tone: "danger" },
  unclear: UNCLEAR,
  too_small: TOO_SMALL,
  not_decided: UNDECIDED,
})
const TOKENS = enumMap(decisionValues)<Badge>({
  better: { label: k("Yeni daha az harcıyor"), tone: "success" },
  worse: { label: k("Yeni daha çok harcıyor"), tone: "danger" },
  unclear: UNCLEAR,
  too_small: TOO_SMALL,
  not_decided: UNDECIDED,
})
const DURATION = enumMap(decisionValues)<Badge>({
  better: { label: k("Yeni daha hızlı"), tone: "success" },
  worse: { label: k("Yeni daha yavaş"), tone: "danger" },
  unclear: UNCLEAR,
  too_small: TOO_SMALL,
  not_decided: UNDECIDED,
})
const DECISION = enumMap(criterionValues)<typeof CHECKS>({
  checks: CHECKS,
  overall: CHECKS,
  duration: DURATION,
  tokens: TOKENS,
})

const REASON = enumMap(undecidedReasonValues)<{ label: string; text: string | null }>({
  same_settings: { label: k("Aynı ayar"), text: null },
  judge_unverified: {
    label: k("Yargıç doğrulanmadı"),
    text: k("Puanlar bilgi içindir. Yargıcın insanla ne kadar örtüştüğü ölçülünce karar da yazılacak."),
  },
  different_times: {
    label: NO_DECISION,
    text: k("Koşular farklı zamanda yapıldı; fark sunucu yoğunluğundan da gelebilir."),
  },
  too_many_errors: { label: NO_DECISION, text: k("Denemelerin %10’undan çoğu hesaba girmedi") },
  too_few_questions: { label: NO_DECISION, text: k("Karar için yeterli soru yok") },
})

const NAME = enumMap(criterionValues)<string>({
  checks: k("Kesin kontroller"),
  overall: k("Genel puan"),
  duration: k("Cevap süresi"),
  tokens: k("Token"),
})

const COLUMNS = "grid grid-cols-2 gap-3 px-4 md:grid-cols-[minmax(9rem,1.3fr)_5.5rem_5.5rem_minmax(14rem,1.7fr)]"

export function CompareCriteria({ comparison: c }: { comparison: EvalComparison }) {
  const { t } = useTranslation()
  // Aynı ayarda süre ve token farkının anlamı yok: yalnız puanlar gösterilir
  const rows = c.same_settings
    ? c.criteria.filter((x) => x.criterion === "checks" || x.criterion === "overall")
    : c.criteria
  return (
    <div role="table" aria-label={t("Ölçütler")} className="rounded-lg border bg-card">
      <div role="row" className={cn(COLUMNS, "py-2.5 text-xs text-muted-foreground max-md:sr-only")}>
        <span role="columnheader">{t("Ölçüt")}</span>
        <span role="columnheader" className="flex items-center gap-1.5">
          <ArmMark arm="base" /> {t("Eski")}
        </span>
        <span role="columnheader" className="flex items-center gap-1.5">
          <ArmMark arm="other" /> {t("Yeni")}
        </span>
        <span role="columnheader">{t("Karar")}</span>
      </div>
      {rows.map((row) => (
        <Row key={row.criterion} row={row} />
      ))}
    </div>
  )
}

function Row({ row }: { row: EvalCriterion }) {
  const { t } = useTranslation()
  const detail = useDetail(row)
  const decided = DECISION[row.criterion][row.decision]
  const badge = row.reason ? { label: REASON[row.reason].label, tone: "neutral" as const } : decided
  return (
    <div role="row" className={cn(COLUMNS, "items-center border-t py-3.5 max-md:nth-2:border-t-0")}>
      <div role="rowheader" className="max-md:col-span-2">
        <p className="text-sm font-semibold">{t(NAME[row.criterion])}</p>
        <p className="text-xs text-muted-foreground">
          <Description row={row} />
        </p>
      </div>
      <Value row={row} arm="base" />
      <Value row={row} arm="other" />
      <div role="cell" className="flex flex-col items-start gap-1 max-md:col-span-2">
        <StatusBadge tone={badge.tone}>{t(badge.label)}</StatusBadge>
        {detail && <span className="text-xs text-muted-foreground">{detail}</span>}
      </div>
    </div>
  )
}

function Value({ row, arm }: { row: EvalCriterion; arm: "base" | "other" }) {
  const { t } = useTranslation()
  const value = row[arm]
  const text =
    value === null
      ? "—"
      : row.criterion === "duration"
        ? t("{{n}} sn", { n: formatSeconds(value) })
        : row.criterion === "tokens"
          ? formatNumber(value)
          : formatPercent(value)
  return (
    <div role="cell" className="flex items-center gap-1.5 text-lg font-semibold tabular-nums">
      <span className="md:hidden">
        <ArmMark arm={arm} />
        <span className="sr-only">{arm === "base" ? t("Eski") : t("Yeni")}</span>
      </span>
      {text}
    </div>
  )
}

function Description({ row }: { row: EvalCriterion }) {
  const { t } = useTranslation()
  const count = row.questions
  if (row.criterion === "overall") return t("Yargıç modelin değerlendirmesi, {{count}} soru", { count })
  if (row.criterion !== "checks") return t("Soru başına ortanca")
  if (row.reason) return t("{{count}} soru", { count })
  return t("Yazdığın ifade, kaynak, araç, davranış ve sınır kuralları; anlam değerlendirilmez · {{count}} soru", {
    count,
  })
}

/** Kararın dayanağı: hangi yönde kaç soru (süre ve tokenda büyük olan kötüdür). */
function useDetail(row: EvalCriterion): string | null {
  const { t } = useTranslation()
  if (row.reason) {
    const text = REASON[row.reason].text
    return text && t(text)
  }
  const sides = { newer: row.other_higher, older: row.base_higher, equal: row.equal }
  if (row.criterion === "tokens") {
    if (row.decision !== "too_small") return t("{{newer}} soruda yeni, {{older}} soruda eski daha çok", sides)
    return row.other_higher > row.base_higher
      ? t("{{newer}} soruda yeni daha çok harcıyor, ama fark %5’in altında", sides)
      : t("{{older}} soruda yeni daha az harcıyor, ama fark %5’in altında", sides)
  }
  if (row.criterion === "duration") {
    if (row.decision !== "too_small") return t("{{newer}} soruda yeni, {{older}} soruda eski daha yavaş", sides)
    return row.other_higher > row.base_higher
      ? t("{{newer}} soruda yeni daha yavaş, ama fark %5’in altında", sides)
      : t("{{older}} soruda yeni daha hızlı, ama fark %5’in altında", sides)
  }
  return row.decision === "unclear"
    ? t("{{newer}} soruda yeni, {{older}} soruda eski daha iyi; bu farkı şanstan ayıramıyoruz", sides)
    : t("{{newer}} soruda yeni, {{older}} soruda eski daha iyi; {{equal}} soruda aynı", sides)
}

/** Taraf işareti: A eski, B yeni; adı yanındaki metin söyler. */
export function ArmMark({ arm }: { arm: "base" | "other" }) {
  return (
    <span
      aria-hidden
      className={cn(
        "inline-grid size-5 shrink-0 place-items-center rounded-sm border text-xs font-semibold",
        arm === "base" ? "bg-secondary text-foreground" : "border-primary bg-primary text-primary-foreground"
      )}
    >
      {arm === "base" ? "A" : "B"}
    </span>
  )
}
