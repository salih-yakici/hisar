import { useState } from "react"
import { ChevronRightIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { Button } from "@/components/ui/button"
import type { AccessEvent, AccessHistoryFilters } from "@/lib/access-history/api"
import { describeAccessEvent, roleText, type DescribeContext } from "@/lib/access-history/describe"
import { useAccessHistory } from "@/lib/access-history/hooks"
import { formatDateTime } from "@/lib/format"
import { permissionLabel } from "@/lib/permission-labels"

/**
 * Erişim geçmişi listesi (EG): Ayarlar › Erişim geçmişi ve kişinin Erişim sekmesi ortak kullanır. Satır cümle +
 * fark özeti; açılınca kazanılan / kaybedilen izin, grup ve rol adları. Yeniden eskiye, "Daha fazla" ile imleçli.
 */
export function AccessHistoryList({
  filters,
  roleName,
  emptyText,
}: {
  filters: AccessHistoryFilters
  roleName: DescribeContext["roleName"]
  emptyText: string
}) {
  const { t } = useTranslation()
  const history = useAccessHistory(filters)
  if (history.isPending) return <LoadingSkeleton rows={5} />
  if (history.isError) return <ErrorState error={history.error} onRetry={() => history.refetch()} />
  const events = history.data.pages.flat()
  if (events.length === 0) return <EmptyState description={emptyText} />
  const ctx: DescribeContext = { t, roleName }
  return (
    <div className="flex flex-col gap-3">
      <ol className="divide-y rounded-lg border" aria-label={t("Erişim geçmişi")}>
        {events.map((e) => (
          <EventRow key={e.id} event={e} ctx={ctx} />
        ))}
      </ol>
      {history.hasNextPage && (
        <Button
          variant="outline"
          className="self-start"
          onClick={() => history.fetchNextPage()}
          disabled={history.isFetchingNextPage}
        >
          {history.isFetchingNextPage ? t("Yükleniyor…") : t("Daha fazla")}
        </Button>
      )}
    </div>
  )
}

function EventRow({ event: e, ctx }: { event: AccessEvent; ctx: DescribeContext }) {
  const { t } = ctx
  const [open, setOpen] = useState(false)
  const lists: [string, string[], (v: string) => string][] = [
    [t("Kazanılan izinler"), e.permissions_added ?? [], (p) => t(permissionLabel(p))],
    [t("Kaybedilen izinler"), e.permissions_removed ?? [], (p) => t(permissionLabel(p))],
    [t("Eklenen gruplar"), e.groups_added ?? [], (g) => g],
    [t("Çıkarılan gruplar"), e.groups_removed ?? [], (g) => g],
    [t("Gruba verilen roller"), e.roles_added ?? [], (r) => roleText(r, ctx)],
    [t("Gruptan alınan roller"), e.roles_removed ?? [], (r) => roleText(r, ctx)],
  ]
  const shown = lists.filter(([, items]) => items.length > 0)
  const added = e.permissions_added?.length ?? 0
  const removed = e.permissions_removed?.length ?? 0
  const detailId = `access-event-${e.id}`
  return (
    <li className="flex flex-col gap-2 px-3 py-2.5 text-sm">
      <div className="flex flex-wrap items-start justify-between gap-x-3 gap-y-1">
        <div className="flex min-w-0 flex-col gap-0.5">
          <span className="break-words">{describeAccessEvent(e, ctx)}</span>
          <time dateTime={e.at} className="text-xs text-muted-foreground tabular-nums">
            {formatDateTime(e.at)}
          </time>
        </div>
        <div className="flex shrink-0 items-center gap-2 text-xs tabular-nums">
          {added > 0 && <span className="text-success">{t("+{{n}} izin", { n: added })}</span>}
          {removed > 0 && <span className="text-destructive">{t("−{{n}} izin", { n: removed })}</span>}
          {shown.length > 0 && (
            <Button
              variant="ghost"
              size="sm"
              aria-expanded={open}
              aria-controls={detailId}
              onClick={() => setOpen((v) => !v)}
            >
              <ChevronRightIcon
                aria-hidden
                className={open ? "rotate-90 transition-transform" : "transition-transform"}
              />
              {open ? t("Gizle") : t("Ayrıntı")}
            </Button>
          )}
        </div>
      </div>
      {open && (
        <dl id={detailId} className="grid gap-2 rounded-md bg-muted/40 p-2.5 text-xs sm:grid-cols-2">
          {shown.map(([label, items, text]) => (
            <div key={label} className="flex flex-col gap-1">
              <dt className="text-muted-foreground">{label}</dt>
              <dd>
                <ul className="flex flex-col gap-0.5">
                  {items.map((v) => (
                    <li key={v}>{text(v)}</li>
                  ))}
                </ul>
              </dd>
            </div>
          ))}
        </dl>
      )}
    </li>
  )
}
