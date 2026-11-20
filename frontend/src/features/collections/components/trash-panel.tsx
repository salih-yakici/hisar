/**
 * Silinenler (YT3 K12 c): silinen doküman aramadan hemen çıkar, `retention_days` gün geri alınır, süre dolunca
 * kalıcı silinir. Geri alma düzenleyene; hemen imha (KVKK) yalnızca koleksiyon silme izni olana.
 */
import { useState } from "react"
import { ArchiveRestoreIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import {
  AlertDialog,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from "@/components/ui/alert-dialog"
import { Button } from "@/components/ui/button"
import { errorMessage } from "@/lib/errors"
import { formatBytes, formatDate } from "@/lib/format"
import { usePurgeDocument, useRestoreDocument, useTrash } from "../hooks/use-collections"
import type { DocumentItem } from "../types"

const DAY_MS = 86_400_000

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
      <p className="text-[13px] text-muted-foreground">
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
  const [open, setOpen] = useState(false)
  const purge = usePurgeDocument()
  const confirm = async () => {
    try {
      await purge.mutateAsync(d.id)
    } catch {
      return
    }
    setOpen(false)
    toast.success(t("“{{name}}” kalıcı olarak silindi.", { name: d.filename }))
  }
  return (
    <AlertDialog
      open={open}
      onOpenChange={(next) => {
        if (purge.isPending) return
        setOpen(next)
        if (!next) purge.reset()
      }}
    >
      <AlertDialogTrigger asChild>
        <Button size="sm" variant="ghost" className="text-destructive hover:text-destructive">
          <span aria-hidden="true">{t("Hemen sil")}</span>
          <span className="sr-only">{t("{{name}} dokümanını hemen kalıcı sil", { name: d.filename })}</span>
        </Button>
      </AlertDialogTrigger>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle className="break-all">
            {t("“{{name}}” hemen kalıcı silinsin mi?", { name: d.filename })}
          </AlertDialogTitle>
          <AlertDialogDescription>
            {t(
              "Geri alınamaz. Kişisel veri silme talebi gibi beklenemeyen durumlar için: doküman, sürümleri ve ham dosyası süre dolmadan silinir."
            )}
          </AlertDialogDescription>
        </AlertDialogHeader>
        {purge.isError && (
          <p role="alert" className="text-sm text-destructive">
            {errorMessage(purge.error)}
          </p>
        )}
        <AlertDialogFooter>
          <AlertDialogCancel disabled={purge.isPending}>{t("Vazgeç")}</AlertDialogCancel>
          <Button variant="destructive" onClick={() => void confirm()} disabled={purge.isPending}>
            {purge.isPending ? t("Siliniyor…") : t("Kalıcı olarak sil")}
          </Button>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  )
}
