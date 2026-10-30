import type { ReactNode } from "react"
import { Link } from "@tanstack/react-router"
import { ArrowRightIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { cn } from "cn"

import { useServiceStatus } from "../hooks/use-overview"

export interface SummaryItem {
  label: string
  value: string
  /** Kısa açıklama (değişim, eşik) */
  hint?: string
  tone?: "neutral" | "good" | "warn" | "bad"
  to?: "/analytics" | "/assistants" | "/collections"
  /** Değerin altında küçük görsel (ör. bütçe çubuğu) */
  extra?: ReactNode
}

const TONE = {
  neutral: "text-foreground",
  good: "text-success",
  warn: "text-warning",
  bad: "text-destructive",
} as const

/** Panel özeti (¼ sütun): birkaç sayı ve servis durumu; ayrıntı Analitik'te. Veri çağırandan (rota). */
export function SummaryRail({ items, loading }: { items: SummaryItem[]; loading?: boolean }) {
  const { t } = useTranslation()
  const status = useServiceStatus()
  const allOk = status.data?.every((s) => s.ok)
  return (
    <aside aria-labelledby="summary-title" className="flex flex-col gap-3">
      <h2 id="summary-title" className="text-base font-semibold">
        {t("Özet")}
      </h2>
      <div className="flex flex-col divide-y rounded-xl border bg-card shadow-xs">
        {loading
          ? Array.from({ length: 4 }, (_, i) => (
              <div key={i} className="flex flex-col gap-2 p-4" aria-hidden>
                <span className="h-3 w-24 animate-pulse rounded bg-muted motion-reduce:animate-none" />
                <span className="h-5 w-16 animate-pulse rounded bg-muted motion-reduce:animate-none" />
              </div>
            ))
          : items.map((item) => {
              const body = (
                <>
                  <span className="text-xs text-muted-foreground">{item.label}</span>
                  <span className={cn("text-xl font-semibold tabular-nums", TONE[item.tone ?? "neutral"])}>
                    {item.value}
                  </span>
                  {item.hint && <span className="text-xs text-muted-foreground">{item.hint}</span>}
                  {item.extra}
                </>
              )
              return item.to ? (
                <Link
                  key={item.label}
                  to={item.to}
                  className="flex flex-col gap-0.5 p-4 outline-none hover:bg-accent/50 focus-visible:ring-3 focus-visible:ring-ring/50"
                >
                  {body}
                </Link>
              ) : (
                <div key={item.label} className="flex flex-col gap-0.5 p-4">
                  {body}
                </div>
              )
            })}
        <div className="flex items-center gap-2 p-4 text-sm">
          <span
            aria-hidden
            className={cn(
              "inline-flex size-2.5 rounded-full",
              status.isPending ? "bg-muted" : allOk ? "bg-success" : "bg-warning"
            )}
          />
          <span className="text-muted-foreground">{t("Servis durumu")}:</span>
          <span className="font-medium" aria-live="polite">
            {status.isPending
              ? t("Denetleniyor…")
              : status.isError
                ? t("Durum bilgisi alınamadı.")
                : allOk
                  ? t("Tümü çalışıyor")
                  : t("Sorun var")}
          </span>
        </div>
        <Link
          to="/analytics"
          className="flex items-center justify-between gap-2 p-4 text-sm font-medium text-primary outline-none hover:bg-accent/50 focus-visible:ring-3 focus-visible:ring-ring/50"
        >
          {t("Analitik'te ayrıntı")}
          <ArrowRightIcon aria-hidden className="size-4" />
        </Link>
      </div>
    </aside>
  )
}
