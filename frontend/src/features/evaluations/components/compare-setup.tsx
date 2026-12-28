/** Yan yana koşuyu kur (IAK Aşama 2): formdaki ayar kayıtlı taslakla ya da bir sürümle birlikte koşar. Değişen ayar,
 * tahmin, kalan hak ve uyarılar başlatmadan önce görünür. */
import { type ReactNode, useState } from "react"
import { useTranslation } from "react-i18next"

import { InlineError } from "@/components/shared/inline-error"
import { WarningNote } from "@/components/shared/warning-note"
import { Button } from "@/components/ui/button"
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select"
import { evalTargetValues } from "@/lib/api-types.gen"
import { formatList, formatNumber } from "@/lib/format"
import { oneOf } from "@/lib/lookup"
import { useEvalEstimate, useStartEvalPair } from "../hooks/use-evaluations"
import { ENOUGH_QUESTIONS, REPEATS, type Repeats, repeatsOf, toMinutes } from "../report"
import type { EvalChange, EvalChanges, EvalDraft, EvalEnvironments, EvalEstimate, EvalRun, EvalTarget } from "../types"
import { ArmMark } from "./compare-criteria"

/** Yan yana koşu günlük haktan iki düşer (iki koşu) */
const PAIR_RUNS = 2

export function CompareSetup({
  assistantId,
  form,
  changes,
  environments,
  caseCount,
  repeats,
  onRepeats,
  notes,
  disabled,
  onStarted,
}: {
  assistantId: string
  form: EvalDraft
  changes: EvalChanges
  environments?: EvalEnvironments
  caseCount: number
  repeats: Repeats
  onRepeats: (n: Repeats) => void
  notes?: ReactNode
  /** Başka koşu sürüyor */
  disabled: boolean
  onStarted: (run: EvalRun) => void
}) {
  const { t } = useTranslation()
  const production = environments?.production ?? null
  const test = environments?.test ?? null
  const [base, setBase] = useState<EvalTarget>(production === null ? "draft" : "production")
  const estimate = useEvalEstimate(assistantId, repeats).data
  const start = useStartEvalPair(assistantId)
  const enough = ENOUGH_QUESTIONS[repeats]
  const noQuota = estimate !== undefined && estimate.runs_left < PAIR_RUNS
  return (
    <section aria-label={t("İki ayarı karşılaştır")} className="flex flex-col gap-3 rounded-lg border bg-card p-4">
      <div className="grid gap-3 sm:grid-cols-2">
        <label className="flex min-w-0 flex-col gap-1.5 text-label">
          <span className="flex items-center gap-1.5">
            <ArmMark arm="base" /> {t("Eski")}
          </span>
          <NativeSelect
            value={base}
            onChange={(e) => {
              const next = e.target.value
              if (oneOf(evalTargetValues, next)) setBase(next)
            }}
          >
            {production !== null && (
              <NativeSelectOption value="production">
                {t("Yayındaki sürüm (v{{v}})", { v: production })}
              </NativeSelectOption>
            )}
            <NativeSelectOption value="draft">{t("Kayıtlı taslak")}</NativeSelectOption>
            {test !== null && (
              <NativeSelectOption value="test">{t("Test sürümü (v{{v}})", { v: test })}</NativeSelectOption>
            )}
          </NativeSelect>
        </label>
        <label className="flex min-w-0 flex-col gap-1.5 text-label">
          <span className="flex items-center gap-1.5">
            <ArmMark arm="other" /> {t("Yeni")}
          </span>
          <NativeSelect disabled value="form">
            <NativeSelectOption value="form">{t("Formdaki ayarlar")}</NativeSelectOption>
          </NativeSelect>
        </label>
      </div>
      {changes(base, (changed) => (
        <>
          {changed && <Changes changed={changed} />}
          {caseCount < enough && (
            <WarningNote>
              <strong className="font-semibold">{t("Bu sette {{count}} soru var.", { count: caseCount })}</strong>{" "}
              {t("Her soru {{count}} kez sorulursa büyük bir fark bile gözden kaçabilir.", { count: repeats })}{" "}
              {t("Bu tekrar sayısında en az {{n}} soru öneririz.", { n: enough })}
            </WarningNote>
          )}
          {notes}
          {noQuota && (
            <WarningNote>
              <strong className="font-semibold">{t("Bugünkü değerlendirme hakkın yetmiyor.")}</strong>{" "}
              {t("Karşılaştırma {{need}} hak kullanır, {{left}} hakkın kaldı. Yarın yeniden deneyebilirsin.", {
                need: PAIR_RUNS,
                left: estimate.runs_left,
              })}
            </WarningNote>
          )}
          <dl className="flex flex-wrap items-end gap-x-7 gap-y-2">
            <Item label={t("Soru")}>{formatNumber(caseCount)}</Item>
            <Item label={t("Tekrar")}>
              <NativeSelect
                size="sm"
                aria-label={t("Tekrar")}
                value={repeats}
                onChange={(e) => {
                  const next = repeatsOf(e.target.value)
                  if (next) onRepeats(next)
                }}
              >
                {REPEATS.map((n) => (
                  <NativeSelectOption key={n} value={n}>
                    {n === 1 ? t("1 kez") : t("{{n}} kez", { n })}
                  </NativeSelectOption>
                ))}
              </NativeSelect>
            </Item>
            {estimate && <Estimate estimate={estimate} />}
          </dl>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <p className="max-w-prose text-xs text-muted-foreground">
              {t("Bağlı sistemlere yazma işlemleri denemede gerçekten yapılmaz.")}{" "}
              {estimate &&
                hasEstimate(estimate) &&
                t("Tahmin önceki koşularına dayanır; yargıcın harcadığı token dahil değildir.")}
            </p>
            <Button
              type="button"
              disabled={disabled || start.isPending || noQuota || changed?.length === 0}
              onClick={() => start.mutate({ assistantId, draft: form, base, repeats }, { onSuccess: onStarted })}
            >
              {start.isPending ? t("Başlatılıyor…") : t("İki ayarı karşılaştır")}
            </Button>
          </div>
          {start.isError && <InlineError error={start.error} />}
        </>
      ))}
    </section>
  )
}

/** Değişen ayarlar: adı, kısa ve gösterilebilir ayarda değeri. Birden çoksa fark hangisinden geldi bilinemez. */
function Changes({ changed }: { changed: EvalChange[] }) {
  const { t } = useTranslation()
  if (changed.length === 0) {
    return (
      <WarningNote>
        <strong className="font-semibold">{t("İki taraf aynı ayarda;")}</strong>{" "}
        {t("formda bir ayarı değiştir. Skill içeriğindeki değişiklik burada ayar sayılmaz.")}
      </WarningNote>
    )
  }
  return (
    <>
      <p className="text-sm break-words text-muted-foreground">
        {t("Değişen:")}{" "}
        {changed.map((c, i) => (
          <span key={c.name}>
            {i > 0 && ", "}
            <strong className="font-semibold text-foreground">{c.name}</strong>
            {c.value && ` (${c.value})`}
          </span>
        ))}
      </p>
      {changed.length > 1 && (
        <WarningNote>
          <strong className="font-semibold">
            {changed.length === 2
              ? t("İki ayar birden değişti:")
              : t("{{n}} ayar birden değişti:", { n: changed.length })}
          </strong>{" "}
          {t("{{names}}. Fark çıkarsa hangisinden geldiği bilinemez.", {
            names: formatList(changed.map((c) => c.name)),
          })}
        </WarningNote>
      )}
    </>
  )
}

const hasEstimate = (e: EvalEstimate) => e.duration_ms !== null || e.tokens !== null
/** Tahmin iki anlamlı basamakla yazılır: 958.412 → 960.000 */
const rounded = (n: number) => formatNumber(Number(n.toPrecision(2)))

function Estimate({ estimate: e }: { estimate: EvalEstimate }) {
  const { t } = useTranslation()
  return (
    <>
      {!hasEstimate(e) && (
        <Item label={t("Tahmini süre ve token")}>{t("Tahmin yok: bu asistanda biten değerlendirme yok")}</Item>
      )}
      {e.duration_ms !== null && (
        <Item label={t("Tahmini süre")}>{t("~{{n}} dk", { n: formatNumber(toMinutes(e.duration_ms)) })}</Item>
      )}
      {e.tokens !== null && <Item label={t("Tahmini token")}>~{rounded(e.tokens)}</Item>}
      <Item label={t("Günlük haktan")}>
        {t("{{need}} (kalan {{left}})", { need: PAIR_RUNS, left: formatNumber(e.runs_left) })}
      </Item>
    </>
  )
}

const Item = ({ label, children }: { label: string; children: ReactNode }) => (
  <div>
    <dt className="text-xs text-muted-foreground">{label}</dt>
    <dd className="text-sm font-semibold tabular-nums">{children}</dd>
  </div>
)
