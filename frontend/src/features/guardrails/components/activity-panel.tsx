/** Koruma › Etkinlik: son 7 / 30 günde engellenen, işaretlenen, maskelenen, yönlendirilen (KYR), izle kipinde
 * "uygulansaydı" olan ve denetlenemeyen sayılar; profil ve kurala göre. Yalnızca sayı; denetlenen metin hiçbir yerde
 * saklanmaz. Kurum anahtarı kapalıyken sayım yapılmaz (not). */
import type { ReactNode } from "react"
import { useTranslation } from "react-i18next"
import { cn } from "cn"

import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { formatNumber } from "@/lib/format"
import { k } from "@/lib/i18n"
import { useGuardActivity, useGuardFloor, useGuardProfiles, useGuardStatus } from "../hooks/use-guard"
import { FINDING_KIND, findingName } from "../labels"
import { activityLines, activityTotals, type ActivityLine, type ActivityTotals } from "../rules"

export const ACTIVITY_DAYS = [7, 30] as const
export type ActivityDays = (typeof ACTIVITY_DAYS)[number]

const TOTALS: { key: keyof ActivityTotals; label: string }[] = [
  { key: "blocked", label: k("Engellenen") },
  { key: "flagged", label: k("İşaretlenen") },
  { key: "masked", label: k("Maskelenen") },
  { key: "redirected", label: k("Yönlendirildi") },
  { key: "would", label: k("Uygulansaydı (izle kipi)") },
  { key: "unchecked", label: k("Denetlenemeyen") },
]
const COLUMNS: { key: keyof ActivityTotals; label: string }[] = [
  { key: "blocked", label: k("Engel") },
  { key: "flagged", label: k("İşaret") },
  { key: "masked", label: k("Maske") },
  { key: "redirected", label: k("Yönlendirildi") },
  { key: "would", label: k("Uygulansaydı") },
  { key: "unchecked", label: k("Denetlenmedi") },
]

export function ActivityPanel({
  days,
  onDays,
  emptyAction,
}: {
  days: ActivityDays
  onDays: (d: ActivityDays) => void
  /** Boş durumda yönlendiren düğme (rota katmanı) */
  emptyAction?: ReactNode
}) {
  const { t } = useTranslation()
  const activity = useGuardActivity(days)
  const profiles = useGuardProfiles()
  const status = useGuardStatus()
  const floor = useGuardFloor()
  const queries = [activity, profiles, status, floor]
  const failed = queries.find((q) => q.isError)

  const body = (() => {
    if (failed) return <ErrorState error={failed.error} onRetry={() => queries.forEach((q) => void q.refetch())} />
    if (!activity.data || !profiles.data || !status.data || !floor.data) return <LoadingSkeleton rows={4} />
    if (activity.data.rows.length === 0)
      return (
        <EmptyState
          description={t(
            "Son {{days}} günde koruma kuralına takılan istek yok. Kurallar işledikçe sayılar burada görünür; kuralları profillerde düzenleyebilirsin.",
            { days }
          )}
          action={emptyAction}
        />
      )
    const totals = activityTotals(activity.data.rows)
    const lines = activityLines(activity.data.rows)
    const topics = [...(floor.data.rules.topics ?? []), ...profiles.data.flatMap((p) => p.policy.rules?.topics ?? [])]
    const profileName = (id: string) => profiles.data.find((p) => p.id === id)?.name ?? t("Silinmiş profil")
    const ruleName = (l: ActivityLine) => t(findingName(l.kind, l.rule, { entities: status.data.entities, topics }))
    const cell = (n: number) => (n ? formatNumber(n) : "—")
    return (
      <div className="flex flex-col gap-4">
        <dl className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
          {TOTALS.map((s) => (
            <div key={s.key} className="flex flex-col gap-1 rounded-lg border bg-card p-4">
              <dt className="text-xs text-muted-foreground">{t(s.label)}</dt>
              <dd className="text-2xl font-semibold tabular-nums">{formatNumber(totals[s.key])}</dd>
            </div>
          ))}
        </dl>
        <div className="hidden rounded-xl border bg-card shadow-xs md:block">
          <Table aria-label={t("Profil ve kurala göre")}>
            <TableHeader>
              <TableRow>
                <TableHead>{t("Profil")}</TableHead>
                <TableHead>{t("Kural")}</TableHead>
                {COLUMNS.map((c) => (
                  <TableHead key={c.key} className="text-right">
                    {t(c.label)}
                  </TableHead>
                ))}
              </TableRow>
            </TableHeader>
            <TableBody>
              {lines.map((l) => (
                <TableRow key={l.key}>
                  <TableCell className="max-w-56 truncate">{profileName(l.profileId)}</TableCell>
                  <TableCell>
                    <span className="flex flex-col">
                      <span className="font-medium">{ruleName(l)}</span>
                      <span className="text-xs text-muted-foreground">{t(FINDING_KIND[l.kind])}</span>
                    </span>
                  </TableCell>
                  {COLUMNS.map((c) => (
                    <TableCell key={c.key} className="text-right tabular-nums">
                      {cell(l[c.key])}
                    </TableCell>
                  ))}
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
        <ul className="flex flex-col gap-3 md:hidden" aria-label={t("Profil ve kurala göre")}>
          {lines.map((l) => (
            <li key={l.key} className="flex flex-col gap-2 rounded-lg border bg-card p-4">
              <span className="font-medium break-words">{ruleName(l)}</span>
              <span className="text-xs text-muted-foreground">
                {profileName(l.profileId)} · {t(FINDING_KIND[l.kind])}
              </span>
              <dl className="grid grid-cols-3 gap-2 text-sm">
                {COLUMNS.map((c) => (
                  <div key={c.key} className="flex flex-col">
                    <dt className="text-xs text-muted-foreground">{t(c.label)}</dt>
                    <dd className="tabular-nums">{cell(l[c.key])}</dd>
                  </div>
                ))}
              </dl>
            </li>
          ))}
        </ul>
      </div>
    )
  })()

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm text-muted-foreground">
          {t("Yalnızca sayılar; denetlenen metin hiçbir yerde saklanmaz.")}
        </p>
        <div role="group" aria-label={t("Dönem")} className="flex gap-1 rounded-lg bg-secondary p-1">
          {ACTIVITY_DAYS.map((d) => (
            <button
              key={d}
              type="button"
              aria-pressed={days === d}
              onClick={() => onDays(d)}
              className={cn(
                "h-8 rounded-md px-3 text-sm transition-[background-color,color,box-shadow] duration-150 outline-none focus-visible:ring-3 focus-visible:ring-ring/50",
                days === d ? "bg-card font-medium shadow-xs" : "text-muted-foreground hover:text-foreground"
              )}
            >
              {t("{{count}} gün", { count: d })}
            </button>
          ))}
        </div>
      </div>
      {status.data?.protection_off && (
        <p className="rounded-lg border border-warning/30 bg-warning/10 p-3 text-sm">
          {t("Koruma kapalıyken sayım yapılmaz.")}
        </p>
      )}
      {body}
    </div>
  )
}
