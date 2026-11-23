import { useId } from "react"
import { Link } from "@tanstack/react-router"
import { ChevronRightIcon, RotateCcwIcon, ShuffleIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { StatusBadge } from "@/components/shared/status-badge"
import { Button } from "@/components/ui/button"
import { Label } from "@/components/ui/label"
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select"
import { formatDateTime, numberFormat } from "@/lib/format"
import type { RunFilters } from "../api"
import { useRuns } from "../hooks/use-runs"
import { CHANNELS, FINISHES, finishOf } from "../runs"
import { lookup } from "@/lib/lookup"

const seconds = (ms: number) => numberFormat({ maximumFractionDigits: 1 }).format(ms / 1000)

/** Koşu izi listesi (ADR-050): asistan, kanal ve sonuç süzgeci; satır tek koşunun zaman çizelgesine gider. */
export function RunsList({
  filters,
  assistants,
  onFilters,
}: {
  filters: RunFilters
  assistants: { slug: string; name: string }[]
  onFilters: (next: Partial<RunFilters>) => void
}) {
  const { t } = useTranslation()
  const runs = useRuns(filters)
  const ids = { assistant: useId(), channel: useId(), finish: useId() }
  const rows = runs.data?.pages.flat() ?? []

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-end gap-3" role="group" aria-label={t("Süzgeç")}>
        <div className="flex min-w-0 flex-1 basis-48 flex-col gap-1.5">
          <Label htmlFor={ids.assistant} className="text-label text-muted-foreground">
            {t("Asistan")}
          </Label>
          <NativeSelect
            id={ids.assistant}
            value={filters.assistant ?? ""}
            onChange={(e) => onFilters({ assistant: e.target.value || undefined })}
          >
            <NativeSelectOption value="">{t("Bütün asistanlar")}</NativeSelectOption>
            {assistants.map((a) => (
              <NativeSelectOption key={a.slug} value={a.slug}>
                {a.name}
              </NativeSelectOption>
            ))}
          </NativeSelect>
        </div>
        <div className="flex min-w-0 flex-1 basis-40 flex-col gap-1.5">
          <Label htmlFor={ids.channel} className="text-label text-muted-foreground">
            {t("Kanal")}
          </Label>
          <NativeSelect
            id={ids.channel}
            value={filters.channel ?? ""}
            onChange={(e) => onFilters({ channel: e.target.value || undefined })}
          >
            <NativeSelectOption value="">{t("Bütün kanallar")}</NativeSelectOption>
            {Object.entries(CHANNELS).map(([value, label]) => (
              <NativeSelectOption key={value} value={value}>
                {t(label)}
              </NativeSelectOption>
            ))}
          </NativeSelect>
        </div>
        <div className="flex min-w-0 flex-1 basis-40 flex-col gap-1.5">
          <Label htmlFor={ids.finish} className="text-label text-muted-foreground">
            {t("Sonuç")}
          </Label>
          <NativeSelect
            id={ids.finish}
            value={filters.finish ?? ""}
            onChange={(e) => onFilters({ finish: e.target.value || undefined })}
          >
            <NativeSelectOption value="">{t("Hepsi")}</NativeSelectOption>
            {Object.entries(FINISHES).map(([value, f]) => (
              <NativeSelectOption key={value} value={value}>
                {t(f.label)}
              </NativeSelectOption>
            ))}
          </NativeSelect>
        </div>
      </div>

      {runs.isPending ? (
        <LoadingSkeleton rows={5} />
      ) : runs.isError ? (
        <ErrorState error={runs.error} onRetry={() => runs.refetch()} />
      ) : rows.length === 0 ? (
        <EmptyState
          description={t(
            "Bu süzgeçle koşu yok. Asistanlar sohbette, API'de ya da gömülü pencerede çalıştıkça burada görünür."
          )}
        />
      ) : (
        <>
          <ol className="flex flex-col divide-y rounded-xl border bg-card shadow-xs" aria-label={t("Koşular")}>
            {rows.map((r) => {
              const finish = lookup(FINISHES, finishOf(r)) ?? FINISHES.error
              return (
                <li key={r.id}>
                  <Link
                    to="/analytics/runs/$runId"
                    params={{ runId: r.id }}
                    className="flex flex-wrap items-center gap-x-4 gap-y-1.5 p-4 outline-none hover:bg-secondary/40 focus-visible:ring-3 focus-visible:ring-ring/50"
                  >
                    <span className="w-36 shrink-0 text-label text-muted-foreground tabular-nums">
                      {formatDateTime(r.started_at)}
                    </span>
                    <span className="flex min-w-0 flex-1 basis-56 flex-col gap-0.5">
                      <span className="flex flex-wrap items-center gap-2">
                        <span className="truncate font-medium">{r.assistant_name}</span>
                        <StatusBadge tone={finish.tone}>{t(finish.label)}</StatusBadge>
                        {r.retries > 0 && (
                          <span className="inline-flex items-center gap-1 text-xs text-warning">
                            <RotateCcwIcon aria-hidden className="size-3" />
                            {t("{{count}} yeniden deneme", { count: r.retries })}
                          </span>
                        )}
                        {r.fallback_used && (
                          <span className="inline-flex items-center gap-1 text-xs text-warning">
                            <ShuffleIcon aria-hidden className="size-3" />
                            {t("yedek model")}
                          </span>
                        )}
                      </span>
                      <span className="text-xs text-muted-foreground">
                        {t(CHANNELS[r.channel] ?? r.channel)} · {t("{{count}} tur", { count: r.turns })} ·{" "}
                        {t("{{count}} araç adımı", { count: r.tool_calls.length })}
                      </span>
                    </span>
                    <span className="text-sm tabular-nums">{t("{{n}} sn", { n: seconds(r.duration_ms) })}</span>
                    <ChevronRightIcon aria-hidden className="size-4 text-muted-foreground" />
                  </Link>
                </li>
              )
            })}
          </ol>
          {runs.hasNextPage && (
            <Button
              variant="outline"
              className="self-center"
              disabled={runs.isFetchingNextPage}
              onClick={() => void runs.fetchNextPage()}
            >
              {runs.isFetchingNextPage ? t("Yükleniyor…") : t("Daha eski koşular")}
            </Button>
          )}
        </>
      )}
    </div>
  )
}
