/**
 * Koleksiyon arşivi ve kalıcı silme (YT3 K12 b, K13): "Sil" yerine "Arşivle" — arşivdeki koleksiyon aramada,
 * asistanlarda ve sohbette kullanılmaz, geri alınır. Kalıcı silme yalnızca arşivden, etki ekranından ve ad yazarak
 * onaydan sonra; kademeyle silmede kurumda dört göz açıksa istek onaya gider.
 */
import { useState } from "react"
import { ArchiveIcon, ArchiveRestoreIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { TypeToConfirm, confirmsName } from "@/components/shared/type-to-confirm"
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
import { isPendingApproval, pendingApprovalMessage } from "@/lib/change-request"
import { errorMessage } from "@/lib/errors"
import { formatNumber } from "@/lib/format"
import {
  useArchiveCollection,
  useCollectionImpact,
  useDeleteCollection,
  useUnarchiveCollection,
} from "../hooks/use-collections"
import type { Collection, CollectionImpact } from "../types"

/** Kademeye göre: düzenleyen arşivler / arşivden çıkarır, silebilen arşivdekini kalıcı siler. */
export function CollectionArchiveControls({
  collection,
  canArchive = true,
  canDelete,
  onDeleted,
}: {
  collection: Collection
  canArchive?: boolean
  canDelete: boolean
  onDeleted: () => void
}) {
  if (!collection.archived_at) return canArchive ? <ArchiveButton collection={collection} /> : null
  return (
    <>
      {canArchive && <UnarchiveButton collection={collection} />}
      {canDelete && <DeleteForeverButton collection={collection} onDeleted={onDeleted} />}
    </>
  )
}

function ImpactList({ impact }: { impact: CollectionImpact }) {
  const { t } = useTranslation()
  const notes = [
    t("{{n}} doküman", { count: impact.documents, n: formatNumber(impact.documents) }),
    impact.trashed_documents > 0 &&
      t("Silinenler'de {{n}} doküman", { count: impact.trashed_documents, n: formatNumber(impact.trashed_documents) }),
    impact.assistants.length > 0
      ? t("Bağlı asistanlar: {{names}}. Bu koleksiyondan yanıt veremezler.", { names: impact.assistants.join(", ") })
      : t("Bu koleksiyonu kullanan asistan yok."),
    impact.busy_documents > 0 &&
      t("{{count}} doküman hâlâ işleniyor; işlem bitmeden arşivlenmez ve silinmez.", {
        count: impact.busy_documents,
      }),
  ].filter(Boolean)
  return (
    <ul className="flex list-disc flex-col gap-1 pl-5 text-sm break-words" aria-label={t("Etkilenecekler")}>
      {notes.map((n) => (
        <li key={String(n)}>{n}</li>
      ))}
    </ul>
  )
}

function ArchiveButton({ collection }: { collection: Collection }) {
  const { t } = useTranslation()
  const [open, setOpen] = useState(false)
  const impact = useCollectionImpact(collection.id, open)
  const archive = useArchiveCollection()
  const busy = impact.data?.busy_documents ?? 0
  const confirm = async () => {
    try {
      await archive.mutateAsync(collection.id)
    } catch {
      return
    }
    toast.success(t("“{{name}}” arşivlendi. İstediğinde arşivden çıkarabilirsin.", { name: collection.name }))
    setOpen(false)
  }
  return (
    <AlertDialog
      open={open}
      onOpenChange={(next) => {
        if (archive.isPending) return
        setOpen(next)
        if (!next) archive.reset()
      }}
    >
      <AlertDialogTrigger asChild>
        <Button variant="outline">
          <ArchiveIcon aria-hidden /> {t("Arşivle")}
        </Button>
      </AlertDialogTrigger>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle className="break-words">
            {t("“{{name}}” arşivlensin mi?", { name: collection.name })}
          </AlertDialogTitle>
          <AlertDialogDescription>
            {t(
              "Arşivdeki koleksiyon aramada, asistanlarda, sohbette ve API'de kullanılmaz; dokümanları silinmez. İstediğinde arşivden çıkarabilirsin."
            )}
          </AlertDialogDescription>
        </AlertDialogHeader>
        {impact.isPending ? (
          <p className="text-sm text-muted-foreground">{t("Bağlı işler kontrol ediliyor…")}</p>
        ) : impact.isError ? (
          <p role="alert" className="text-sm text-destructive">
            {errorMessage(impact.error)}
          </p>
        ) : (
          <ImpactList impact={impact.data} />
        )}
        {archive.isError && (
          <p role="alert" className="text-sm text-destructive">
            {errorMessage(archive.error)}
          </p>
        )}
        <AlertDialogFooter>
          <AlertDialogCancel disabled={archive.isPending}>{t("Vazgeç")}</AlertDialogCancel>
          <Button onClick={() => void confirm()} disabled={archive.isPending || impact.isPending || busy > 0}>
            {archive.isPending ? t("Arşivleniyor…") : t("Arşivle")}
          </Button>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  )
}

function UnarchiveButton({ collection }: { collection: Collection }) {
  const { t } = useTranslation()
  const unarchive = useUnarchiveCollection()
  const go = async () => {
    try {
      await unarchive.mutateAsync(collection.id)
    } catch (e) {
      toast.error(errorMessage(e))
      return
    }
    toast.success(
      t("“{{name}}” arşivden çıkarıldı; aramada ve asistanlarda yeniden kullanılır.", { name: collection.name })
    )
  }
  return (
    <Button variant="outline" onClick={() => void go()} disabled={unarchive.isPending}>
      <ArchiveRestoreIcon aria-hidden /> {t("Arşivden çıkar")}
    </Button>
  )
}

function DeleteForeverButton({ collection, onDeleted }: { collection: Collection; onDeleted: () => void }) {
  const { t } = useTranslation()
  const [open, setOpen] = useState(false)
  const [typed, setTyped] = useState("")
  const impact = useCollectionImpact(collection.id, open)
  const remove = useDeleteCollection()
  // mutateAsync: liste yenilenince sayfa sökülür; await sonrası her durumda çalışır (bkz. eski silme diyaloğu)
  const confirm = async () => {
    let result
    try {
      result = await remove.mutateAsync(collection.id)
    } catch {
      return
    }
    setOpen(false)
    if (isPendingApproval(result)) {
      toast.info(pendingApprovalMessage())
      return
    }
    toast.success(t("“{{name}}” kalıcı olarak silindi.", { name: collection.name }))
    onDeleted()
  }
  const busy = impact.data?.busy_documents ?? 0
  return (
    <AlertDialog
      open={open}
      onOpenChange={(next) => {
        if (remove.isPending) return
        setOpen(next)
        if (!next) {
          remove.reset()
          setTyped("")
        }
      }}
    >
      <AlertDialogTrigger asChild>
        <Button variant="ghost" className="text-destructive hover:text-destructive">
          {t("Kalıcı sil")}
        </Button>
      </AlertDialogTrigger>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle className="break-words">
            {t("“{{name}}” kalıcı olarak silinsin mi?", { name: collection.name })}
          </AlertDialogTitle>
          <AlertDialogDescription>
            {t(
              "Geri alınamaz. Dokümanlar, Silinenler'dekiler, arama dizini ve ham dosyalar silinir; bağlı asistanlardan çıkar. Denetim kaydı kalır."
            )}
          </AlertDialogDescription>
        </AlertDialogHeader>
        {impact.isPending ? (
          <p className="text-sm text-muted-foreground">{t("Bağlı işler kontrol ediliyor…")}</p>
        ) : (
          impact.data && <ImpactList impact={impact.data} />
        )}
        <TypeToConfirm name={collection.name} value={typed} onChange={setTyped} disabled={remove.isPending} />
        {remove.isError && (
          <p role="alert" className="text-sm text-destructive">
            {errorMessage(remove.error)}
          </p>
        )}
        <AlertDialogFooter>
          <AlertDialogCancel disabled={remove.isPending}>{t("Vazgeç")}</AlertDialogCancel>
          <Button
            variant="destructive"
            onClick={() => void confirm()}
            disabled={remove.isPending || busy > 0 || !confirmsName(typed, collection.name)}
          >
            {remove.isPending ? t("Siliniyor…") : t("Kalıcı olarak sil")}
          </Button>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  )
}
