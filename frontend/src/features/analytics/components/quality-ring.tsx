import type { ReactNode } from "react"
import { ArrowDownRightIcon, ArrowUpRightIcon, MinusIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { cn } from "cn"

import { dateFormat, numberFormat } from "@/lib/format"
import type { AssistantInsights } from "../api"

type Eval = AssistantInsights["evals"][number]

const pct = (v: number) => numberFormat({ style: "percent", maximumFractionDigits: 0 }).format(v)
const tone = (score: number) =>
  score >= 0.8 ? "var(--success)" : score >= 0.6 ? "var(--warning)" : "var(--destructive)"

/**
 * Kalite skoru halkası (ADR-024): son değerlendirmenin doğru oranı; yanında önceki 3 ölçüm ve değişim. Ölçüm
 * yoksa boş halka ve ne yapılacağı (`empty`).
 */
export function QualityRing({ evals, empty }: { evals: Eval[]; empty: ReactNode }) {
  const { t } = useTranslation()
  const [latest, ...older] = evals
  const previous = older.slice(0, 3)
  const r = 42
  const circumference = 2 * Math.PI * r
  const score = latest?.score ?? 0
  const when = dateFormat({ day: "numeric", month: "short" })
  return (
    <section aria-labelledby="quality-title" className="flex flex-col gap-4 rounded-xl border bg-card p-5 shadow-xs">
      <h2 id="quality-title" className="text-base font-semibold">
        {t("Kalite skoru")}
      </h2>
      <div className="flex flex-wrap items-center gap-6">
        <div className="relative size-32 shrink-0">
          <svg viewBox="0 0 100 100" className="size-full -rotate-90" aria-hidden>
            <circle cx="50" cy="50" r={r} fill="none" stroke="var(--muted)" strokeWidth="9" />
            {latest && (
              <circle
                cx="50"
                cy="50"
                r={r}
                fill="none"
                stroke={tone(score)}
                strokeWidth="9"
                strokeLinecap="round"
                strokeDasharray={`${circumference * score} ${circumference}`}
                className="transition-[stroke-dasharray] duration-700 motion-reduce:transition-none"
              />
            )}
          </svg>
          <div
            className="absolute inset-0 flex flex-col items-center justify-center"
            role="img"
            aria-label={latest ? t("Kalite skoru {{score}}", { score: pct(score) }) : t("Henüz ölçülmedi")}
          >
            <span className="text-2xl font-semibold tabular-nums">{latest ? pct(score) : "—"}</span>
            {latest && (
              <span className="text-[11px] text-muted-foreground tabular-nums">
                {latest.passed}/{latest.total}
              </span>
            )}
          </div>
        </div>
        <div className="flex min-w-0 flex-1 flex-col gap-2">
          {!latest ? (
            <div className="text-sm text-muted-foreground">{empty}</div>
          ) : (
            <>
              <p className="text-[13px] text-muted-foreground">
                {t("{{passed}} doğru · {{partial}} kısmi · {{failed}} yanlış · {{when}}", {
                  passed: latest.passed,
                  partial: latest.partial,
                  failed: latest.failed,
                  when: latest.finished_at ? when.format(new Date(latest.finished_at)) : "—",
                })}
              </p>
              {previous.length > 0 ? (
                <ol className="flex flex-col gap-1.5" aria-label={t("Önceki ölçümler")}>
                  {previous.map((e, i) => {
                    const newer = i === 0 ? latest : previous[i - 1]
                    const delta = newer.score - e.score
                    const Icon = delta > 0 ? ArrowUpRightIcon : delta < 0 ? ArrowDownRightIcon : MinusIcon
                    return (
                      <li key={e.run_id} className="flex items-center gap-3 text-[13px]">
                        <span className="w-16 shrink-0 text-muted-foreground tabular-nums">
                          {e.finished_at ? when.format(new Date(e.finished_at)) : "—"}
                        </span>
                        <span className="w-10 font-medium tabular-nums">{pct(e.score)}</span>
                        <span
                          className={cn(
                            "flex items-center gap-0.5 text-xs tabular-nums",
                            delta > 0 ? "text-success" : delta < 0 ? "text-destructive" : "text-muted-foreground"
                          )}
                          title={t("Sonraki ölçüme göre")}
                        >
                          <Icon aria-hidden className="size-3.5" />
                          {delta !== 0 && pct(Math.abs(delta))}
                        </span>
                      </li>
                    )
                  })}
                </ol>
              ) : (
                <p className="text-[13px] text-muted-foreground">{t("Önceki ölçüm yok.")}</p>
              )}
            </>
          )}
        </div>
      </div>
    </section>
  )
}
