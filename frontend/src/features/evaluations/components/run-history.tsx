/** Geçmiş sekmesi: koşular yeniden eskiye; yan yana koşu iki ardışık satırdır, önce formdaki ayar (IAK). */
import { useTranslation } from "react-i18next"

import { StatusBadge } from "@/components/shared/status-badge"
import { formatDateTime, formatPercent } from "@/lib/format"
import { baseArm, runSource, score } from "../report"
import { RUN_STATUS } from "../run-status"
import type { EvalRun } from "../types"

export function RunHistory({
  runs,
  selected,
  onSelect,
}: {
  runs: EvalRun[]
  selected: string | null
  onSelect: (id: string) => void
}) {
  const { t } = useTranslation()
  return (
    <ul className="flex flex-col divide-y rounded-lg border bg-card" aria-label={t("Geçmiş")}>
      {runs.map((r) => {
        const status = RUN_STATUS[r.status]
        const source = runSource(r)
        return (
          <li key={r.id}>
            <button
              type="button"
              onClick={() => onSelect(r.id)}
              aria-current={r.id === selected ? "true" : undefined}
              className="flex w-full flex-wrap items-center gap-3 px-4 py-3 text-left text-sm outline-none hover:bg-secondary/50 focus-visible:ring-3 focus-visible:ring-ring/50 aria-[current]:bg-primary/5"
            >
              <span className="w-28 font-semibold tabular-nums">
                {r.status === "done" ? formatPercent(score(r)) : `${r.done}/${r.total}`}
              </span>
              <StatusBadge tone={status.tone}>{t(status.label)}</StatusBadge>
              {(baseArm(runs, r) || r.base_for_run_id) && (
                <StatusBadge tone="neutral">
                  {r.base_for_run_id ? t("Yan yana · eski") : t("Yan yana · yeni")}
                </StatusBadge>
              )}
              {r.draft && <StatusBadge tone="neutral">{t("Kaydedilmemiş ayarlar")}</StatusBadge>}
              <span className="ml-auto text-xs text-muted-foreground tabular-nums">
                {[
                  formatDateTime(r.created_at),
                  t(source.label, { v: source.v }),
                  t("{{n}} tekrar", { n: r.repeats }),
                ].join(" · ")}
              </span>
            </button>
          </li>
        )
      })}
    </ul>
  )
}
