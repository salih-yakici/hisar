/** Sesli görüşme listesi (SES S6b): asistan, bitiş nedeni, duygu ve yalnızca hatalılar süzgeci; satır görüşmenin
 * ayrıntısına (transkript ve analiz) gider. Sayfa başına 25. */
import { useId } from "react"
import { Link } from "@tanstack/react-router"
import { ChevronRightIcon, DownloadIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { cn } from "cn"

import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { StatusBadge } from "@/components/shared/status-badge"
import { Button } from "@/components/ui/button"
import { Label } from "@/components/ui/label"
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select"
import { Switch } from "@/components/ui/switch"
import { formatDateTime } from "@/lib/format"
import { CALL_PAGE, type CallFilters, outcomesCsvUrl } from "../api"
import { END_REASONS, MOOD_TONE, SENTIMENTS, SENTIMENT_FILTERS, formatSeconds, percent } from "../calls"
import { useCalls } from "../hooks/use-calls"

export function CallsList({
  filters,
  assistants,
  onFilters,
  selectedId,
  onSelect,
}: {
  filters: CallFilters
  assistants: { slug: string; name: string }[]
  onFilters: (next: Partial<CallFilters>) => void
  /** Verilirse satır seçilir (liste + transkript yan yana); yoksa ayrıntı sayfasına gider */
  selectedId?: string
  onSelect?: (id: string) => void
}) {
  const { t } = useTranslation()
  const calls = useCalls(filters)
  const ids = { assistant: useId(), reason: useId(), sentiment: useId(), errors: useId(), csv: useId() }
  const names = new Map(assistants.map((a) => [a.slug, a.name]))
  const page = filters.page ?? 0
  const total = calls.data?.total ?? 0
  const filtered = !!(filters.assistant || filters.end_reason || filters.sentiment || filters.errors || filters.check)

  return (
    <section aria-labelledby="calls-list" className="flex min-w-0 flex-col gap-4">
      <h2 id="calls-list" className="text-base font-semibold">
        {t("Görüşmeler")}
      </h2>
      <div className="flex flex-wrap items-end gap-3" role="group" aria-label={t("Süzgeç")}>
        <div className="flex min-w-0 flex-1 basis-48 flex-col gap-1.5">
          <Label htmlFor={ids.assistant} className="text-label text-muted-foreground">
            {t("Asistan")}
          </Label>
          <NativeSelect
            id={ids.assistant}
            value={filters.assistant ?? ""}
            onChange={(e) => onFilters({ assistant: e.target.value || undefined, page: 0 })}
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
          <Label htmlFor={ids.reason} className="text-label text-muted-foreground">
            {t("Bitiş nedeni")}
          </Label>
          <NativeSelect
            id={ids.reason}
            value={filters.end_reason ?? ""}
            onChange={(e) => onFilters({ end_reason: e.target.value || undefined, page: 0 })}
          >
            <NativeSelectOption value="">{t("Hepsi")}</NativeSelectOption>
            {Object.entries(END_REASONS).map(([value, label]) => (
              <NativeSelectOption key={value} value={value}>
                {t(label)}
              </NativeSelectOption>
            ))}
          </NativeSelect>
        </div>
        <div className="flex min-w-0 flex-1 basis-40 flex-col gap-1.5">
          <Label htmlFor={ids.sentiment} className="text-label text-muted-foreground">
            {t("Kullanıcının tonu")}
          </Label>
          <NativeSelect
            id={ids.sentiment}
            value={filters.sentiment ?? ""}
            onChange={(e) => onFilters({ sentiment: e.target.value || undefined, page: 0 })}
          >
            <NativeSelectOption value="">{t("Hepsi")}</NativeSelectOption>
            {SENTIMENT_FILTERS.map((value) => (
              <NativeSelectOption key={value} value={value}>
                {t(SENTIMENTS[value])}
              </NativeSelectOption>
            ))}
          </NativeSelect>
        </div>
        <div className="flex min-h-9 items-center gap-2 pb-2">
          <Switch
            id={ids.errors}
            checked={!!filters.errors}
            onCheckedChange={(v: boolean) => onFilters({ errors: v || undefined, page: 0 })}
          />
          <Label htmlFor={ids.errors} className="text-sm">
            {t("Yalnızca hatalılar")}
          </Label>
        </div>
        <div className="flex min-h-9 flex-col gap-1 pb-2">
          {filters.assistant ? (
            <Button asChild variant="outline" size="sm">
              <a
                href={outcomesCsvUrl({ assistant: filters.assistant, start: filters.start, end: filters.end })}
                download
              >
                <DownloadIcon aria-hidden />
                {t("Sonuçları indir (CSV)")}
              </a>
            </Button>
          ) : (
            <>
              <Button variant="outline" size="sm" disabled aria-describedby={ids.csv}>
                <DownloadIcon aria-hidden />
                {t("Sonuçları indir (CSV)")}
              </Button>
              <span id={ids.csv} className="text-xs text-muted-foreground">
                {t("Görüşme sonucunu indirmek için bir asistan seç.")}
              </span>
            </>
          )}
        </div>
      </div>

      {calls.isPending ? (
        <LoadingSkeleton rows={5} />
      ) : calls.isError ? (
        <ErrorState error={calls.error} onRetry={() => calls.refetch()} />
      ) : calls.data.items.length === 0 ? (
        <EmptyState
          description={
            filtered
              ? t("Bu süzgeçle görüşme yok. Süzgeci değiştir ya da dönemi genişlet.")
              : t(
                  "Bu dönemde sesli görüşme yok. Ses kanalı açık bir asistanla Playground ya da Sohbet'ten görüşme başlatınca burada görünür."
                )
          }
          action={
            filtered ? undefined : (
              <Button asChild variant="outline">
                <Link to="/playground">{t("Playground'a git")}</Link>
              </Button>
            )
          }
        />
      ) : (
        <>
          <ol className="flex flex-col divide-y rounded-xl border bg-card shadow-xs" aria-label={t("Görüşmeler")}>
            {calls.data.items.map((c) => (
              <li key={c.id}>
                {onSelect ? (
                  <button
                    type="button"
                    aria-pressed={selectedId === c.id}
                    onClick={() => onSelect(c.id)}
                    className={cn(
                      "flex w-full flex-wrap items-center gap-x-4 gap-y-1.5 p-4 text-left outline-none hover:bg-secondary/40 focus-visible:ring-3 focus-visible:ring-ring/50",
                      selectedId === c.id && "bg-voice-soft"
                    )}
                  >
                    <span className="w-36 shrink-0 text-label text-muted-foreground tabular-nums">
                      {formatDateTime(c.created_at)}
                    </span>
                    <span className="flex min-w-0 flex-1 basis-56 flex-col gap-0.5">
                      <span className="flex flex-wrap items-center gap-2">
                        <span className="truncate font-medium">{names.get(c.assistant) ?? c.assistant}</span>
                        {c.errors.length > 0 && (
                          <StatusBadge tone="danger">{t("{{count}} hata", { count: c.errors.length })}</StatusBadge>
                        )}
                        {c.sentiment && (
                          <StatusBadge tone={MOOD_TONE[c.sentiment]}>{t(SENTIMENTS[c.sentiment])}</StatusBadge>
                        )}
                      </span>
                      <span className="truncate text-xs text-muted-foreground">
                        {c.actor} · {t(END_REASONS[c.end_reason] ?? c.end_reason)} ·{" "}
                        {t("{{count}} soru-cevap", { count: c.turns })}
                        {c.quality_score != null ? ` · ${t("Kalite {{p}}", { p: percent(c.quality_score) })}` : ""}
                      </span>
                    </span>
                    <span className="text-sm tabular-nums">{formatSeconds(c.duration_s, t)}</span>
                    <ChevronRightIcon aria-hidden className="size-4 text-muted-foreground" />
                  </button>
                ) : (
                  <Link
                    to="/analytics/calls/$callId"
                    params={{ callId: c.id }}
                    className="flex flex-wrap items-center gap-x-4 gap-y-1.5 p-4 outline-none hover:bg-secondary/40 focus-visible:ring-3 focus-visible:ring-ring/50"
                  >
                    <span className="w-36 shrink-0 text-label text-muted-foreground tabular-nums">
                      {formatDateTime(c.created_at)}
                    </span>
                    <span className="flex min-w-0 flex-1 basis-56 flex-col gap-0.5">
                      <span className="flex flex-wrap items-center gap-2">
                        <span className="truncate font-medium">{names.get(c.assistant) ?? c.assistant}</span>
                        {c.errors.length > 0 && (
                          <StatusBadge tone="danger">{t("{{count}} hata", { count: c.errors.length })}</StatusBadge>
                        )}
                        {c.sentiment && (
                          <StatusBadge tone={MOOD_TONE[c.sentiment]}>{t(SENTIMENTS[c.sentiment])}</StatusBadge>
                        )}
                      </span>
                      <span className="truncate text-xs text-muted-foreground">
                        {c.actor} · {t(END_REASONS[c.end_reason] ?? c.end_reason)} ·{" "}
                        {t("{{count}} soru-cevap", { count: c.turns })}
                        {c.quality_score != null ? ` · ${t("Kalite {{p}}", { p: percent(c.quality_score) })}` : ""}
                      </span>
                    </span>
                    <span className="text-sm tabular-nums">{formatSeconds(c.duration_s, t)}</span>
                    <ChevronRightIcon aria-hidden className="size-4 text-muted-foreground" />
                  </Link>
                )}
              </li>
            ))}
          </ol>
          <div className="flex flex-wrap items-center justify-between gap-3 text-label text-muted-foreground">
            <span className="tabular-nums">
              {t("{{from}}–{{to}} / {{total}} görüşme", {
                from: page * CALL_PAGE + 1,
                to: page * CALL_PAGE + calls.data.items.length,
                total,
              })}
            </span>
            <div className="flex gap-2">
              <Button variant="outline" size="sm" disabled={page === 0} onClick={() => onFilters({ page: page - 1 })}>
                {t("Önceki")}
              </Button>
              <Button
                variant="outline"
                size="sm"
                disabled={(page + 1) * CALL_PAGE >= total}
                onClick={() => onFilters({ page: page + 1 })}
              >
                {t("Sonraki")}
              </Button>
            </div>
          </div>
          <p className="text-xs text-muted-foreground">
            {t(
              "Görüşmenin yazısı ve analizi denetim için {{days}} gün saklanır, sonra silinir; süre, hata ve puan kalır. Ses saklanmaz.",
              { days: calls.data.retention_days }
            )}
          </p>
        </>
      )}
    </section>
  )
}
