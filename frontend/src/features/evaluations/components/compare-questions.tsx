/** Soru soru sonuç (IAK): ortak denemelerde geçen sayısı. Farklı sonuç verenler önce; tek soruya "iyi / kötü" denmez,
 * renk yok. */
import { useTranslation } from "react-i18next"

import type { EvalComparison } from "../types"

type Question = EvalComparison["questions"][number]
const differs = ({ overall }: Question) => (overall !== null && overall.base !== overall.other ? 1 : 0)

export function CompareQuestions({ questions }: { questions: Question[] }) {
  const { t } = useTranslation()
  if (!questions.length) return null
  const sorted = [...questions].sort((a, b) => differs(b) - differs(a) || a.position - b.position)
  const rate = (passed: number | undefined, trials: number | undefined) =>
    passed === undefined ? "—" : `${passed}/${trials}`
  return (
    <section aria-labelledby="compare-questions" className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h4 id="compare-questions" className="text-sm font-semibold">
          {t("Soru soru · genel puan")}
        </h4>
        <span className="text-xs text-muted-foreground">{t("Farklı sonuç verenler önce")}</span>
      </div>
      <ol aria-labelledby="compare-questions" className="flex flex-col divide-y rounded-lg border bg-card">
        {sorted.map((q) => (
          <li key={q.position} className="flex flex-wrap items-baseline gap-x-3 gap-y-1 px-4 py-3">
            <span className="w-6 shrink-0 text-right text-xs text-muted-foreground tabular-nums">{q.position + 1}</span>
            <span className="min-w-0 flex-1 basis-3/4 text-sm break-words sm:basis-0">{q.question}</span>
            <span className="flex shrink-0 gap-3 text-xs tabular-nums max-sm:pl-9">
              <span>{t("Eski {{rate}}", { rate: rate(q.overall?.base, q.overall?.trials) })}</span>
              <span>{t("Yeni {{rate}}", { rate: rate(q.overall?.other, q.overall?.trials) })}</span>
            </span>
          </li>
        ))}
      </ol>
    </section>
  )
}
