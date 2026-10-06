import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { StatusBadge } from "@/components/shared/status-badge"
import { Button } from "@/components/ui/button"
import { errorMessage } from "@/lib/errors"
import { formatDateTime } from "@/lib/format"
import { useMcpPending, useReviewMcp } from "../hooks"
import type { OpsMcp } from "../types"
import { ReasonDialog } from "./reason-dialog"

/** MCP bağlantı onayı (ADR-021): adresi ve kartı gözden geçir; bulut barındırmada veri kurum dışına çıkar. */
export function McpPanel() {
  const { t } = useTranslation()
  const pending = useMcpPending()
  if (pending.isPending) return <LoadingSkeleton rows={3} />
  if (pending.isError) return <ErrorState error={pending.error} onRetry={() => pending.refetch()} />
  if (pending.data.length === 0)
    return (
      <EmptyState description={t("Onay bekleyen MCP bağlantısı yok. Kurumlar bağlantı ekleyince burada görünür.")} />
    )
  return (
    <ul className="flex flex-col gap-3" aria-label={t("Onay bekleyen MCP bağlantıları")}>
      {pending.data.map((c) => (
        <McpRow key={c.connection_id} item={c} />
      ))}
    </ul>
  )
}

function McpRow({ item }: { item: OpsMcp }) {
  const { t } = useTranslation()
  const review = useReviewMcp()
  const cloud = item.hosting === "bulut"
  return (
    <li className="flex min-w-0 flex-col gap-3 rounded-lg border bg-card p-4 md:flex-row md:items-center md:justify-between">
      <div className="flex min-w-0 flex-col gap-1">
        <div className="flex flex-wrap items-center gap-2">
          <span className="font-medium">{item.name}</span>
          <StatusBadge tone={cloud ? "warning" : "neutral"}>
            {cloud ? t("Veri dışarı çıkar") : t("Kurum içi")}
          </StatusBadge>
          <StatusBadge tone="neutral">{item.catalog_slug ?? t("Özel")}</StatusBadge>
        </div>
        <span className="truncate font-mono text-xs text-muted-foreground" translate="no">
          {item.url}
        </span>
        <span className="text-xs text-muted-foreground">
          {t("{{tenant}} · {{when}}", { tenant: item.tenant_slug, when: formatDateTime(item.created_at) })}
        </span>
        {review.isError && (
          <p role="alert" className="text-sm text-destructive">
            {errorMessage(review.error)}
          </p>
        )}
      </div>
      <div className="flex shrink-0 gap-2">
        <Button
          disabled={review.isPending}
          onClick={() =>
            review.mutate(
              { id: item.connection_id, approve: true },
              { onSuccess: () => toast.success(t("{{name}} onaylandı.", { name: item.name })) }
            )
          }
        >
          {t("Onayla")}
        </Button>
        <ReasonDialog
          trigger={
            <Button variant="outline" className="text-destructive hover:text-destructive" disabled={review.isPending}>
              {t("Reddet")}
            </Button>
          }
          title={t("{{name}} bağlantısı reddedilsin mi?", { name: item.name })}
          description={t("Kurum bağlantıyı kullanamaz; gerekçe kuruma gösterilir.")}
          confirmLabel={t("Reddet")}
          pendingLabel={t("Reddediliyor…")}
          pending={review.isPending}
          error={review.isError ? review.error : null}
          onReset={() => review.reset()}
          onConfirm={(reason, close) =>
            review.mutate(
              { id: item.connection_id, approve: false, reason },
              {
                onSuccess: () => {
                  close()
                  toast.success(t("{{name}} reddedildi.", { name: item.name }))
                },
              }
            )
          }
        />
      </div>
    </li>
  )
}
