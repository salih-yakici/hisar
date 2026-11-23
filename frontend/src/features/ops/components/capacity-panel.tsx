/** Canlı kapasite (ADR-087): kurumun kapısında çalışan ve sırada bekleyen kök koşu, eşzamanlı sınırına karşı.
 * 10 sn'de bir yenilenir; sırada bekleyen varsa darboğaz o kurumda. `slug` verilirse yalnızca o kurum. */
import { Link } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"

import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { StatusBadge } from "@/components/shared/status-badge"
import { useCapacity } from "../hooks"
import type { OpsCapacity } from "../types"
import { CAPACITY } from "@/lib/health-thresholds"

export function CapacityPanel({ slug }: { slug?: string }) {
  const { t } = useTranslation()
  const capacity = useCapacity()
  const rows = (capacity.data ?? []).filter((r) => !slug || r.slug === slug)
  return (
    <section aria-labelledby="capacity-title" className="flex flex-col gap-3 rounded-xl border bg-card p-5 shadow-xs">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 id="capacity-title" className="text-base font-semibold">
          {t("Canlı kapasite")}
        </h2>
        <span className="text-xs text-muted-foreground">{t("10 saniyede bir yenilenir")}</span>
      </div>
      {capacity.isPending ? (
        <LoadingSkeleton rows={2} />
      ) : capacity.isError ? (
        <ErrorState error={capacity.error} onRetry={() => void capacity.refetch()} />
      ) : rows.length === 0 ? (
        <p className="text-sm text-muted-foreground">
          {t(
            "Etkin kurum yok ya da kapı okunamadı (Redis). Kurum etkinleşince çalışan ve sırada bekleyen burada görünür."
          )}
        </p>
      ) : (
        <ul className="flex flex-col gap-3" aria-live="polite">
          {rows.map((r) => (
            <CapacityRow key={r.slug} row={r} linked={!slug} />
          ))}
        </ul>
      )}
    </section>
  )
}

function CapacityRow({ row: r, linked }: { row: OpsCapacity; linked: boolean }) {
  const { t } = useTranslation()
  const limit = Math.max(r.limit, 1)
  const used = Math.min(r.active / limit, 1)
  const queued = Math.min(r.waiting / limit, 1 - used)
  const tone = r.waiting > 0 ? "danger" : used >= CAPACITY.warn ? "warning" : "success"
  const bar = { danger: "bg-destructive", warning: "bg-warning", success: "bg-success" }[tone]
  return (
    <li className="flex flex-col gap-1.5">
      <div className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1 text-sm">
        {linked ? (
          <Link
            to="/ops/tenants/$slug"
            params={{ slug: r.slug }}
            className="min-w-0 truncate font-medium underline-offset-4 hover:underline"
          >
            {r.name}
          </Link>
        ) : (
          <span className="font-medium">{r.name}</span>
        )}
        <span className="flex items-center gap-2 text-label text-muted-foreground tabular-nums">
          {t("{{active}} / {{limit}} çalışıyor", { active: r.active, limit: r.limit })}
          {r.waiting > 0 && <StatusBadge tone="danger">{t("{{count}} sırada", { count: r.waiting })}</StatusBadge>}
        </span>
      </div>
      <div
        className="flex h-2 overflow-hidden rounded-full bg-muted"
        role="img"
        aria-label={t("{{active}} / {{limit}} çalışıyor, {{waiting}} sırada", {
          active: r.active,
          limit: r.limit,
          waiting: r.waiting,
        })}
      >
        <div className={`h-full ${bar}`} style={{ width: `${used * 100}%` }} />
        {queued > 0 && <div className="h-full bg-destructive/40" style={{ width: `${queued * 100}%` }} />}
      </div>
    </li>
  )
}
