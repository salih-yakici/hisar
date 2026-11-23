import { useTranslation } from "react-i18next"

import { formatCompact } from "../metrics"
import type { NamedUsage } from "../types"
import { useFormatSpend } from "@/lib/currency-provider"

/** Kırılım listesi (asistan, anahtar, model): ad, istek çubuğu, token, harcama. */
export function UsageBreakdown({ title, items, empty }: { title: string; items: NamedUsage[]; empty: string }) {
  const { t } = useTranslation()
  const formatSpend = useFormatSpend()
  const max = Math.max(1, ...items.map((i) => i.metrics.requests))
  return (
    <section className="flex flex-col gap-3 rounded-xl border bg-card p-5 shadow-xs">
      <h2 className="text-base font-semibold">{title}</h2>
      {items.length === 0 ? (
        <p className="text-sm text-muted-foreground">{empty}</p>
      ) : (
        <ul className="flex flex-col gap-3">
          {items.map((it) => (
            <li key={`${it.kind}-${it.name}`} className="flex flex-col gap-1.5">
              <div className="flex items-baseline justify-between gap-3 text-sm">
                <span className="truncate">{it.name || t("Diğer (araç çağrısı, başarısız istek)")}</span>
                <span className="shrink-0 text-label text-muted-foreground tabular-nums">
                  {t("{{requests}} istek · {{tokens}} token", {
                    requests: formatCompact(it.metrics.requests),
                    tokens: formatCompact(it.metrics.tokens),
                  })}
                  {it.metrics.spend > 0 && ` · ${formatSpend(it.metrics.spend)}`}
                </span>
              </div>
              <div className="h-1.5 overflow-hidden rounded-full bg-muted">
                <div
                  className="h-full rounded-full bg-chart-1"
                  style={{ width: `${Math.max(2, (it.metrics.requests / max) * 100)}%` }}
                />
              </div>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}
