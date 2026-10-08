import { useTranslation } from "react-i18next"

import { formatDateTime, numberFormat } from "@/lib/format"
import type { AssistantInsights } from "../api"

const pct = (v: number) => numberFormat({ style: "percent", maximumFractionDigits: 0 }).format(v)

/** Son kalite ölçümleri (ADR-024): en son skor ve öncekine göre değişim; taslak denemeleri sayılmaz. */
export function QualityScores({ evals, action }: { evals: AssistantInsights["evals"]; action?: React.ReactNode }) {
  const { t } = useTranslation()
  const [latest, previous] = evals
  const change = latest && previous ? latest.score - previous.score : null
  return (
    <section className="flex flex-col gap-3 rounded-xl border bg-card p-5 shadow-xs">
      <div className="flex items-start justify-between gap-3">
        <h3 className="text-base font-semibold">{t("Kalite skoru")}</h3>
        {action}
      </div>
      {!latest ? (
        <p className="text-sm text-muted-foreground">
          {t("Henüz değerlendirme yok. Bir altın set oluşturup koşturunca skor burada görünür.")}
        </p>
      ) : (
        <>
          <div className="flex items-baseline gap-3">
            <span className="text-3xl font-semibold tabular-nums">{pct(latest.score)}</span>
            {change !== null && change !== 0 && (
              <span className={change > 0 ? "text-sm text-success" : "text-sm text-destructive"}>
                {change > 0 ? "▲" : "▼"} {pct(Math.abs(change))}
              </span>
            )}
          </div>
          <p className="text-[13px] text-muted-foreground">
            {t("{{passed}}/{{total}} doğru · {{partial}} kısmi · {{failed}} yanlış · {{when}}", {
              passed: latest.passed,
              total: latest.total,
              partial: latest.partial,
              failed: latest.failed,
              when: latest.finished_at ? formatDateTime(latest.finished_at) : "—",
            })}
          </p>
          {evals.length > 1 && (
            <ol className="flex flex-col gap-1.5" aria-label={t("Önceki değerlendirmeler")}>
              {evals.map((e) => (
                <li key={e.run_id} className="flex items-center gap-3 text-[13px]">
                  <span className="w-28 shrink-0 text-muted-foreground tabular-nums">
                    {e.finished_at ? formatDateTime(e.finished_at) : "—"}
                  </span>
                  <span className="h-1.5 flex-1 overflow-hidden rounded-full bg-muted">
                    <span className="block h-full rounded-full bg-chart-1" style={{ width: `${e.score * 100}%` }} />
                  </span>
                  <span className="w-10 text-right tabular-nums">{pct(e.score)}</span>
                </li>
              ))}
            </ol>
          )}
        </>
      )}
    </section>
  )
}
