/** Karşılaştır sekmesi (IAK Aşama 1): biten iki koşu seçilir (URL'de), fark ve karar sunucudan gelir. */
import type { ReactNode } from "react"
import { useTranslation } from "react-i18next"

import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { InlineError } from "@/components/shared/inline-error"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { WarningNote } from "@/components/shared/warning-note"
import { Button } from "@/components/ui/button"
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select"
import { definitionFieldLabel } from "@/lib/definition-fields"
import { messageForCode } from "@/lib/errors"
import { dateFormat } from "@/lib/format"
import { isActive } from "../api"
import { useEvalComparison } from "../hooks/use-evaluations"
import { baseArm, comparedRuns, runSource } from "../report"
import type { EvalComparison, EvalRun, EvalSearch } from "../types"
import { ArmMark, CompareCriteria } from "./compare-criteria"
import { CompareQuestions } from "./compare-questions"

export function ComparePanel({
  assistantId,
  runs,
  selected,
  onSelect,
  hasCases,
  onAddCases,
  onStart,
  startDisabled,
}: {
  assistantId: string
  runs: EvalRun[]
  selected: Pick<EvalSearch, "base" | "other">
  onSelect: (next: Pick<EvalSearch, "base" | "other">) => void
  hasCases: boolean
  onAddCases: () => void
  onStart: () => void
  startDisabled: boolean
}) {
  const { t } = useTranslation()
  const pair = comparedRuns(runs, selected)
  // Yan yana koşu sürerken eski sonuç gösterilmez: puanlar iki taraf da bitince gelir (ilerleme koşu çubuğunda)
  const pairRunning = runs.some((r) => r.base_for_run_id && isActive(r))
  const comparison = useEvalComparison(assistantId, pair?.base.id, pair?.other.id)
  if (pairRunning) return null
  const failed = runs.find((r) => r.id === selected.other && r.status === "failed")
  const failure = failed && (
    <InlineError>
      {t("Koşu tamamlanamadı:")} {messageForCode(failed.error ?? "")}
    </InlineError>
  )
  if (!pair) {
    return failure || hasCases ? (
      <>
        {failure}
        <EmptyState
          title={t("Karşılaştırmak için ikinci bir koşu gerekir")}
          description={t("Bir ayarı değiştir, değerlendirmeyi yeniden çalıştır; iki sonucu burada yan yana görürsün.")}
          action={
            <Button type="button" onClick={onStart} disabled={startDisabled}>
              {t("Değerlendirmeyi başlat")}
            </Button>
          }
        />
      </>
    ) : (
      <EmptyState
        description={t("Önce soru setine soru ekle ve kaydet.")}
        action={
          <Button type="button" variant="outline" onClick={onAddCases}>
            {t("Soru ekle")}
          </Button>
        }
      />
    )
  }
  const { done, base, other } = pair
  return (
    <div className="flex flex-col gap-4">
      {failure}
      <div className="grid gap-3 rounded-lg border bg-card p-4 sm:grid-cols-2">
        <RunSelect
          label={
            <>
              <ArmMark arm="base" /> {t("Karşılaştırılan (eski)")}
            </>
          }
          runs={done}
          value={base.id}
          onChange={(id) => onSelect({ base: id, other: other.id })}
        />
        <RunSelect
          label={
            <>
              <ArmMark arm="other" /> {t("Yeni")}
            </>
          }
          runs={done}
          value={other.id}
          onChange={(id) => onSelect({ base: base.id, other: id })}
        />
      </div>
      {base.id === other.id ? (
        <WarningNote>{messageForCode("eval_compare_same_run")}</WarningNote>
      ) : comparison.isPending ? (
        <LoadingSkeleton rows={4} />
      ) : comparison.isError ? (
        <ErrorState error={comparison.error} onRetry={() => void comparison.refetch()} />
      ) : (
        <Result comparison={comparison.data} base={base} />
      )}
    </div>
  )
}

function RunSelect({
  label,
  runs,
  value,
  onChange,
}: {
  label: ReactNode
  runs: EvalRun[]
  value: string
  onChange: (id: string) => void
}) {
  const { t } = useTranslation()
  const when = dateFormat({ day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" })
  const source = (r: EvalRun) => {
    if (r.draft) return baseArm(runs, r) ? t("Formdaki ayar") : t("Kaydedilmemiş ayarlar")
    const { label, v } = runSource(r)
    return t(label, { v })
  }
  return (
    <label className="flex min-w-0 flex-col gap-1.5 text-label">
      <span className="flex items-center gap-1.5">{label}</span>
      <NativeSelect value={value} onChange={(e) => onChange(e.target.value)}>
        {runs.map((r) => (
          <NativeSelectOption key={r.id} value={r.id}>
            {[source(r), when.format(new Date(r.created_at)), t("{{n}} tekrar", { n: r.repeats })].join(" · ")}
          </NativeSelectOption>
        ))}
      </NativeSelect>
    </label>
  )
}

function Result({ comparison: c, base }: { comparison: EvalComparison; base: EvalRun }) {
  const { t } = useTranslation()
  const checks = c.criteria.find((x) => x.criterion === "checks")
  return (
    <>
      {c.side_by_side && <SideBySide changed={c.changed_settings ?? []} version={base.target !== "draft"} />}
      <Excluded comparison={c} />
      {c.repeats_differ && (
        <Note>{t("Tekrar sayıları farklı; adil olsun diye ortak {{n}} tekrar kullanıldı.", { n: c.repeats })}</Note>
      )}
      {checks?.reason === "too_few_questions" && checks.questions > 0 && (
        <WarningNote>
          <strong className="font-semibold">
            {t("Hesaba giren {{n}} soruda kesin kontrol var;", { n: checks.questions })}
          </strong>{" "}
          {t("karar için en az {{min}} gerekir. Sorulara olmazsa olmaz ifade ya da beklenen kaynak ekleyebilirsin.", {
            min: c.min_questions,
          })}
        </WarningNote>
      )}
      {c.same_settings && (
        <Note>
          <strong className="font-semibold">{t("İki koşu aynı ayarla yapılmış, bu yüzden karar yazılmaz.")}</strong>{" "}
          {t(
            "Görünen fark, asistanın aynı soruya her seferinde biraz farklı cevap vermesinden gelir. Belgeler, alt asistan, skill, model ya da platform değiştiyse fark ondan da gelebilir."
          )}
        </Note>
      )}
      <CompareCriteria comparison={c} />
      {checks?.decision === "unclear" && (
        <Note>
          {t(
            "Bu, iki ayarın aynı olduğu anlamına gelmez. Daha net bir sonuç için sete soru ekle; tekrarı artırmak da yardım eder."
          )}
        </Note>
      )}
      {!c.same_settings && (
        <p className="text-xs text-muted-foreground">
          {t(
            'Asıl ölçüt puandır; çok ölçüte bakınca birinin şansla öne çıkması daha olasıdır. Fark şans eseri çıkabilecek kadar küçükse "Fark belirsiz" yazar.'
          )}
        </p>
      )}
      <CompareQuestions questions={c.questions} />
    </>
  )
}

/** Birlikte koşan iki ayar: değişen ayarların yalnız adı; ad gelmediyse (yetki, okunamayan tanım) o cümle yok. */
function SideBySide({ changed, version }: { changed: string[]; version: boolean }) {
  const { t } = useTranslation()
  const names = [...new Set(changed.map((field) => t(definitionFieldLabel(field))))]
  return (
    <Note>
      {t("İki ayar birlikte koştu; sorular dönüşümlü soruldu.")}
      {names.length > 0 && (
        <>
          {" "}
          {t("Değişen ayar:")} <strong className="font-semibold">{names.join(", ")}</strong>
          {version && (
            <span className="block text-xs text-muted-foreground">
              {t("Skill içeriğindeki değişiklik burada yazmaz.")}
            </span>
          )}
        </>
      )}
    </Note>
  )
}

/** Hesaba girmeyen sorular nedeniyle: cevapsız deneme taraf taraf, değişen soru, yalnız bir koşuda olan soru. */
function Excluded({ comparison: c }: { comparison: EvalComparison }) {
  const { t } = useTranslation()
  const { changed, only_base: onlyBase, only_other: onlyOther, no_answer: noAnswer } = c.excluded
  const total = changed + onlyBase + onlyOther + noAnswer
  const reasons = [
    c.unanswered_base + c.unanswered_other > 0 &&
      t("Cevap alınamadı: eski {{old}}, yeni {{new}}.", { old: c.unanswered_base, new: c.unanswered_other }),
    changed === 1 && t("Bir sorunun beklentisi ya da kayıtlı yanıtı iki koşu arasında değişti."),
    changed > 1 && t("{{n}} sorunun beklentisi ya da kayıtlı yanıtı iki koşu arasında değişti.", { n: changed }),
    onlyBase + onlyOther > 0 &&
      t("Tek koşuda olan soru: eski {{old}}, yeni {{new}}.", { old: onlyBase, new: onlyOther }),
  ].filter(Boolean)
  if (!reasons.length) return null
  return (
    <WarningNote>
      {total > 0 && <strong className="font-semibold">{t("{{count}} soru hesaba girmedi.", { count: total })} </strong>}
      {reasons.join(" ")}
    </WarningNote>
  )
}

const Note = ({ children }: { children: ReactNode }) => (
  <p className="rounded-md border bg-secondary/60 px-3 py-2 text-sm">{children}</p>
)
