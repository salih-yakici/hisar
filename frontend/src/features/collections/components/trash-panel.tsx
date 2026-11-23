/**
 * Silinenler (YT3 K12 c): silinen doküman aramadan hemen çıkar, `retention_days` gün geri alınır, süre dolunca
 * kalıcı silinir. Geri alma düzenleyene; hemen imha (KVKK) yalnızca koleksiyon silme izni olana.
 */
import { ArchiveRestoreIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { ConfirmDialog } from "@/components/shared/confirm-dialog"
import { Button } from "@/components/ui/button"
import { errorMessage } from "@/lib/errors"
import { formatBytes, formatDate } from "@/lib/format"
import { usePurgeDocument, useRestoreDocument, useTrash } from "../hooks/use-collections"
import type { DocumentItem } from "../types"
import { DAY_MS } from "@/lib/query-timing"

/** Kalıcı silinmesine kalan gün (en az 0). */
export function daysLeft(deletedAt: string, retentionDays: number, now = Date.now()): number {
  return Math.max(0, Math.ceil((new Date(deletedAt).getTime() + retentionDays * DAY_MS - now) / DAY_MS))
}

export function TrashPanel({
  collectionId,
  canRestore,
  canPurge,
}: {
  collectionId: string
  canRestore: boolean
  canPurge: boolean
}) {
  const { t } = useTranslation()
  const trash = useTrash(collectionId, true)
  if (trash.isPending) return <LoadingSkeleton rows={3} />
  if (trash.isError) return <ErrorState error={trash.error} onRetry={() => trash.refetch()} />
  const { documents, retention_days: days } = trash.data
  return (
    <div className="flex flex-col gap-3">
      <p className="text-label text-muted-foreground">
        {t("Silinen doküman aramada kullanılmaz; {{days}} gün içinde geri alınabilir, sonra kalıcı silinir.", {
          days,
        })}
      </p>
      {documents.length === 0 ? (
        <EmptyState description={t("Silinenler boş. Dokümanlar sekmesinde sildiğin dosyalar burada bekler.")} />
      ) : (
        <ul className="flex flex-col divide-y rounded-lg border bg-card" aria-label={t("Silinenler")}>
          {documents.map((d) => (
            <li key={d.id} className="flex flex-wrap items-center gap-x-4 gap-y-2 p-4">
              <div className="flex min-w-0 flex-1 basis-56 flex-col gap-0.5">
                <span className="font-medium break-all">{d.filename}</span>
                <span className="text-xs text-muted-foreground tabular-nums">
                  {[
                    formatBytes(d.size_bytes),
                    d.deleted_at && t("Silindi: {{date}}", { date: formatDate(d.deleted_at) }),
                    d.deleted_at && t("{{count}} gün sonra kalıcı silinir", { count: daysLeft(d.deleted_at, days) }),
                  ]
                    .filter(Boolean)
                    .join(" · ")}
                </span>
              </div>
              <div className="flex items-center gap-1">
                {canRestore && <RestoreButton document={d} />}
                {canPurge && <PurgeButton document={d} />}
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

function RestoreButton({ document: d }: { document: DocumentItem }) {
  const { t } = useTranslation()
  const restore = useRestoreDocument()
  const go = async () => {
    try {
      await restore.mutateAsync(d.id)
    } catch (e) {
      toast.error(errorMessage(e))
      return
    }
    toast.success(t("“{{name}}” geri alındı; yeniden aranıyor.", { name: d.filename }))
  }
  return (
    <Button size="sm" variant="outline" onClick={() => void go()} disabled={restore.isPending}>
      <ArchiveRestoreIcon aria-hidden />
      <span aria-hidden="true">{t("Geri al")}</span>
      <span className="sr-only">{t("{{name}} dokümanını geri al", { name: d.filename })}</span>
    </Button>
  )
}

function PurgeButton({ document: d }: { document: DocumentItem }) {
  const { t } = useTranslation()
  const purge = usePurgeDocument()
  const confirm = () =>
    purge.mutateAsync(d.id).then(() => {
      toast.success(t("“{{name}}” kalıcı olarak silindi.", { name: d.filename }))
    })
  return (
    <ConfirmDialog
      title={t("“{{name}}” hemen kalıcı silinsin mi?", { name: d.filename })}
      description={t(
        "Geri alınamaz. Kişisel veri silme talebi gibi beklenemeyen durumlar için: doküman, sürümleri ve ham dosyası süre dolmadan silinir."
      )}
      confirmLabel={t("Kalıcı olarak sil")}
      pendingLabel={t("Siliniyor…")}
      mutation={purge}
      onConfirm={confirm}
      trigger={
        <Button size="sm" variant="ghost" className="text-destructive hover:text-destructive">
          <span aria-hidden="true">{t("Hemen sil")}</span>
          <span className="sr-only">{t("{{name}} dokümanını hemen kalıcı sil", { name: d.filename })}</span>
        </Button>
      }
    />
  )
}
