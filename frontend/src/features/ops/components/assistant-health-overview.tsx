import { Link } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"

import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { StatusBadge } from "@/components/shared/status-badge"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { formatCompact, numberFormat } from "@/lib/format"
import { k, translate } from "@/lib/i18n"
import { useAssistantHealthOverview } from "../hooks"
import type { OpsAssistantHealth } from "../types"

export const HEALTH_PERIODS = [
  { days: 1, label: k("Son 24 saat") },
  { days: 7, label: k("Son 7 gün") },
  { days: 30, label: k("Son 30 gün") },
] as const

const FLAGS: Record<string, { label: string; tone: "danger" | "warning" | "neutral" }> = {
  errors: { label: k("Bizim hatamız yüksek"), tone: "danger" },
  slow: { label: k("Yavaş"), tone: "warning" },
  not_found: { label: k("Çok bulamadım"), tone: "neutral" },
}

const pct = (part: number, whole: number) =>
  whole ? numberFormat({ style: "percent", maximumFractionDigits: 1 }).format(part / whole) : "—"
/** Memnuniyet (ADR-036): 👍 / (👍 + 👎); geri bildirim yoksa "—". Yalnızca sayı. */
const satisfaction = (r: OpsAssistantHealth) => pct(r.liked, r.liked + r.disliked)
const sec = (ms: number) => translate("{{n}} sn", { n: numberFormat({ maximumFractionDigits: 1 }).format(ms / 1000) })

/**
 * Kurumlar arası asistan sağlığı (ADR-032): eşik aşanlar önce. "Bizim hatamız" = model, zaman aşımı, iç hata,
 * arama — kurumun kendi bütçesi ya da koruma kuralı sayılmaz. Memnuniyet: kullanıcıların 👍 / 👎 oranı (ADR-036).
 * Yalnızca sayılar; ayrıntı kurum sayfasında.
 */
export function AssistantHealthOverview({ days }: { days: number }) {
  const { t } = useTranslation()
  const health = useAssistantHealthOverview(days)
  if (health.isPending) return <LoadingSkeleton rows={6} />
  if (health.isError) return <ErrorState error={health.error} onRetry={() => void health.refetch()} />
  const { rows, thresholds } = health.data
  if (rows.length === 0) {
    return <EmptyState description={t("Bu dönemde hiçbir kurumda asistan çağrısı yok.")} />
  }
  const flagged = rows.filter((r) => r.flags.length > 0).length
  return (
    <div className="flex flex-col gap-3">
      <p className="text-sm text-muted-foreground" aria-live="polite">
        {flagged ? t("{{count}} asistan eşik aşıyor.", { count: flagged }) : t("Eşik aşan asistan yok.")}{" "}
        {t(
          "Eşikler: bizim hatamız %{{error}}, en yavaş %5 {{p95}}, bulamadım %{{nf}}; en az {{min}} çağrıda değerlendirilir.",
          {
            error: thresholds.error_rate * 100,
            p95: sec(thresholds.p95_ms),
            nf: thresholds.not_found_rate * 100,
            min: thresholds.min_runs,
          }
        )}
      </p>
      <ul className="flex flex-col gap-3 md:hidden">
        {rows.map((r) => (
          <li
            key={`${r.tenant_slug}/${r.assistant_slug}`}
            className="flex flex-col gap-2 rounded-xl border bg-card p-4"
          >
            <RowName row={r} />
            <span className="text-[13px] text-muted-foreground tabular-nums">
              {t("{{runs}} çağrı · hata {{err}} · p95 {{p95}} · bulamadım {{nf}}", {
                runs: formatCompact(r.runs),
                err: pct(r.our_errors, r.runs),
                p95: sec(r.p95_ms),
                nf: pct(r.not_found, r.runs),
              })}
            </span>
            <span className="text-[13px] text-muted-foreground tabular-nums">
              {t("memnuniyet {{rate}} · {{count}} geri bildirim", {
                rate: satisfaction(r),
                count: r.liked + r.disliked,
              })}
            </span>
            <Flags row={r} />
          </li>
        ))}
      </ul>
      <div className="hidden overflow-x-auto rounded-xl border bg-card shadow-xs md:block">
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>{t("Kurum › asistan")}</TableHead>
              <TableHead className="text-right">{t("Çağrı")}</TableHead>
              <TableHead className="text-right">{t("Bizim hatamız")}</TableHead>
              <TableHead className="text-right">{t("Tüm hatalar")}</TableHead>
              <TableHead className="text-right">{t("En yavaş %5")}</TableHead>
              <TableHead className="text-right">{t("Bulamadım")}</TableHead>
              <TableHead className="text-right">{t("Ort. bağlam")}</TableHead>
              <TableHead className="text-right">{t("Memnuniyet")}</TableHead>
              <TableHead>{t("Durum")}</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {rows.map((r) => (
              <TableRow key={`${r.tenant_slug}/${r.assistant_slug}`}>
                <TableCell className="max-w-72">
                  <RowName row={r} />
                </TableCell>
                <TableCell className="text-right tabular-nums">{formatCompact(r.runs)}</TableCell>
                <TableCell className="text-right tabular-nums">{pct(r.our_errors, r.runs)}</TableCell>
                <TableCell className="text-right tabular-nums">{pct(r.errors, r.runs)}</TableCell>
                <TableCell className="text-right tabular-nums">{sec(r.p95_ms)}</TableCell>
                <TableCell className="text-right tabular-nums">{pct(r.not_found, r.runs)}</TableCell>
                <TableCell className="text-right tabular-nums">
                  {r.avg_context_tokens ? formatCompact(r.avg_context_tokens) : "—"}
                </TableCell>
                <TableCell
                  className="text-right tabular-nums"
                  title={t("{{up}} beğeni, {{down}} beğenmeme", { up: r.liked, down: r.disliked })}
                >
                  {satisfaction(r)}
                  {r.liked + r.disliked > 0 && (
                    <span className="ml-1 text-xs text-muted-foreground">({r.liked + r.disliked})</span>
                  )}
                </TableCell>
                <TableCell>
                  <Flags row={r} />
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </div>
    </div>
  )
}

function RowName({ row }: { row: OpsAssistantHealth }) {
  return (
    <Link
      to="/yonetim/kurumlar/$slug"
      params={{ slug: row.tenant_slug }}
      className="flex min-w-0 flex-col rounded-sm outline-none hover:underline focus-visible:ring-3 focus-visible:ring-ring/50"
    >
      <span className="truncate font-medium">{row.assistant_name}</span>
      <span className="truncate text-xs text-muted-foreground">{row.tenant_name}</span>
    </Link>
  )
}

function Flags({ row }: { row: OpsAssistantHealth }) {
  const { t } = useTranslation()
  if (row.flags.length === 0) return <span className="text-xs text-muted-foreground">{t("Normal")}</span>
  return (
    <span className="flex flex-wrap gap-1">
      {row.flags.map((f) => (
        <StatusBadge key={f} tone={FLAGS[f]?.tone ?? "neutral"}>
          {t(FLAGS[f]?.label ?? f)}
        </StatusBadge>
      ))}
    </span>
  )
}
