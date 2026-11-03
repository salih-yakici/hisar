/**
 * Analitik › Değer (KK-C): asistanların kuruma kazandırdığı — tahmini kazanılan süre, tamamlanan iş, bağlı sistemlere
 * yazılan işlem, görev koşusu, memnuniyet; önceki döneme göre değişim. Süre tahminidir: iş × "bir iş kaç dakika"
 * (asistan başına değiştirilir, yoksa önerilen varsayılan). CSV ve yazdır / PDF (tarayıcının kendi yazdırması).
 */
import { useId, useState } from "react"
import { ClockIcon, DownloadIcon, ListChecksIcon, PencilLineIcon, PrinterIcon, SmileIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { StatusBadge } from "@/components/shared/status-badge"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { errorMessage } from "@/lib/errors"
import { numberFormat } from "@/lib/format"
import { useSaveValueMinutes, useValue } from "../hooks/use-value"
import { formatCompact, percentChange } from "../metrics"
import type { RangeKey } from "../range"
import type { AssistantValue, ValueReport } from "../types"
import { download } from "./format"
import { StatCard } from "./stat-card"
import { printValue, valueCsv } from "./value-export"

const VISIBLE = 8
const hoursText = (h: number) => numberFormat({ maximumFractionDigits: 1 }).format(h)

export function ValuePanel({ range }: { range: RangeKey }) {
  const { t } = useTranslation()
  const value = useValue(range)
  if (value.isPending) return <LoadingSkeleton rows={3} />
  if (value.isError) return <ErrorState error={value.error} onRetry={() => void value.refetch()} />
  const v = value.data
  const rated = v.totals.liked + v.totals.disliked
  return (
    <section className="flex flex-col gap-4 rounded-xl border bg-card p-5 shadow-xs" aria-labelledby="value-title">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex min-w-0 flex-col gap-1">
          <h2 id="value-title" className="text-base font-semibold">
            {t("Değer")}
          </h2>
          <p className="text-[13px] text-muted-foreground">
            {t(
              "Asistanların bu dönemde kurumuna kazandırdığı. Süre tahminidir: tamamlanan iş × bir işin kazandırdığı dakika (asistan başına değiştirebilirsin)."
            )}
          </p>
        </div>
        <div className="flex gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={() => download(`hisar-deger-${v.start}-${v.end}.csv`, valueCsv(v))}
          >
            <DownloadIcon aria-hidden /> {t("CSV")}
          </Button>
          <Button variant="outline" size="sm" onClick={() => printValue(v, t)}>
            <PrinterIcon aria-hidden /> {t("Yazdır / PDF")}
          </Button>
        </div>
      </div>
      <div className="grid grid-cols-2 gap-3 sm:gap-4 lg:grid-cols-4">
        <StatCard
          label={t("Tahmini kazanılan süre")}
          icon={ClockIcon}
          value={t("{{hours}} saat", { hours: hoursText(v.totals.hours) })}
          change={percentChange(v.totals.hours, v.previous.hours)}
        />
        <StatCard
          label={t("Tamamlanan iş")}
          icon={ListChecksIcon}
          value={formatCompact(v.totals.done)}
          change={percentChange(v.totals.done, v.previous.done)}
          hint={t("{{count}} görev koşusu", { count: v.totals.task_runs })}
        />
        <StatCard
          label={t("Sistemlere yazılan işlem")}
          icon={PencilLineIcon}
          value={formatCompact(v.totals.writes + v.totals.auto_writes)}
          change={percentChange(v.totals.writes + v.totals.auto_writes, v.previous.writes + v.previous.auto_writes)}
          hint={t("{{approved}} onaylı · {{auto}} görevin kendisi · {{rejected}} vazgeçildi", {
            approved: v.totals.writes,
            auto: v.totals.auto_writes,
            rejected: v.totals.rejected,
          })}
        />
        <StatCard
          label={t("Memnuniyet")}
          icon={SmileIcon}
          value={
            rated ? numberFormat({ style: "percent", maximumFractionDigits: 0 }).format(v.totals.liked / rated) : "—"
          }
          hint={t("{{up}} beğeni · {{down}} beğenmeme", { up: v.totals.liked, down: v.totals.disliked })}
        />
      </div>
      <Assistants report={v} />
    </section>
  )
}

function Assistants({ report }: { report: ValueReport }) {
  const { t } = useTranslation()
  const [all, setAll] = useState(false)
  if (report.assistants.length === 0)
    return (
      <p className="text-sm text-muted-foreground">
        {t("Bu dönemde tamamlanan iş yok. Asistanlar kullanıldıkça kazandırdıkları burada görünür.")}
      </p>
    )
  const rows = all ? report.assistants : report.assistants.slice(0, VISIBLE)
  const max = Math.max(1, ...report.assistants.map((a) => a.hours))
  return (
    <div className="flex flex-col gap-2">
      <h3 className="text-sm font-semibold">{t("En çok kazandıran asistanlar")}</h3>
      <ul className="flex flex-col divide-y">
        {rows.map((a) => (
          <AssistantRow key={a.slug} row={a} share={a.hours / max} />
        ))}
      </ul>
      {!all && report.assistants.length > VISIBLE && (
        <Button variant="ghost" size="sm" className="self-start" onClick={() => setAll(true)}>
          {t("Tümünü göster ({{count}})", { count: report.assistants.length })}
        </Button>
      )}
    </div>
  )
}

function AssistantRow({ row, share }: { row: AssistantValue; share: number }) {
  const { t } = useTranslation()
  const id = useId()
  const save = useSaveValueMinutes()
  const [editing, setEditing] = useState(false)
  const [draft, setDraft] = useState(String(row.minutes))
  const minutes = Number(draft)
  const valid = draft.trim() !== "" && Number.isInteger(minutes) && minutes >= 0 && minutes <= 600
  const submit = async (value: number | null) => {
    if (!row.assistant_id) return
    try {
      await save.mutateAsync({ assistantId: row.assistant_id, minutes: value })
    } catch (e) {
      toast.error(errorMessage(e))
      return
    }
    setEditing(false)
    toast.success(t("“{{name}}” için dakika güncellendi.", { name: row.name }))
  }
  return (
    <li className="flex flex-col gap-1.5 py-2.5">
      <div className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1 text-sm">
        <span className="min-w-0 truncate font-medium">{row.name}</span>
        <span className="shrink-0 text-[13px] text-muted-foreground tabular-nums">
          {t("~{{hours}} saat", { hours: hoursText(row.hours) })}
        </span>
      </div>
      <div className="h-1.5 overflow-hidden rounded-full bg-muted" aria-hidden>
        <div className="h-full rounded-full bg-primary" style={{ width: `${Math.max(2, share * 100)}%` }} />
      </div>
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-muted-foreground tabular-nums">
        <span>{t("{{count}} iş", { count: row.done })}</span>
        {row.writes > 0 && <span>{t("{{count}} yazma", { count: row.writes })}</span>}
        {row.task_runs > 0 && <span>{t("{{count}} görev koşusu", { count: row.task_runs })}</span>}
        <span>{t("{{count}} kişi", { count: row.people })}</span>
        {editing ? (
          <span className="flex items-center gap-1.5">
            <label htmlFor={id} className="sr-only">
              {t("Bir iş kaç dakika kazandırır")}
            </label>
            <Input
              id={id}
              type="number"
              inputMode="numeric"
              min={0}
              max={600}
              value={draft}
              aria-invalid={!valid}
              onChange={(e) => setDraft(e.target.value)}
              className="h-7 w-20 text-xs tabular-nums"
            />
            <span>{t("dk / iş")}</span>
            <Button size="sm" className="h-7" disabled={!valid || save.isPending} onClick={() => void submit(minutes)}>
              {t("Kaydet")}
            </Button>
            {row.custom && (
              <Button
                size="sm"
                variant="ghost"
                className="h-7"
                disabled={save.isPending}
                onClick={() => void submit(null)}
              >
                {t("Önerilene dön")}
              </Button>
            )}
            <Button size="sm" variant="ghost" className="h-7" onClick={() => setEditing(false)}>
              {t("Vazgeç")}
            </Button>
          </span>
        ) : (
          <span className="flex items-center gap-1.5">
            {t("{{minutes}} dk / iş", { minutes: row.minutes })}
            {!row.custom && <StatusBadge tone="neutral">{t("Önerilen")}</StatusBadge>}
            {row.assistant_id && (
              <button
                type="button"
                onClick={() => {
                  setDraft(String(row.minutes))
                  setEditing(true)
                }}
                className="rounded text-primary underline-offset-2 hover:underline focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"
                aria-label={t("“{{name}}” için dakikayı değiştir", { name: row.name })}
              >
                {t("Değiştir")}
              </button>
            )}
          </span>
        )}
      </div>
    </li>
  )
}
