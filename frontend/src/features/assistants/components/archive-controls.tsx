/**
 * Asistan arşivi (AR, ADR-074): "Sil" yerine "Arşivle". Arşivdeki asistan hiçbir kanalda çalışmaz, konuşmaları okunur
 * kalır, geri alınabilir. Kalıcı silme yalnızca arşivden, `siler` kademesi (YT3) ya da silme izniyle (düzenleme
 * vermez) ve ad yazarak onayla; kullanılıyorsa engellenir, kademeyle silmede dört göz açıksa istek onaya gider.
 */
import { useState } from "react"
import { ArchiveIcon, ArchiveRestoreIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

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
import { TypeToConfirm, confirmsName } from "@/components/shared/type-to-confirm"
import { Button } from "@/components/ui/button"
import { ApiError } from "@/lib/api-error"
import { isPendingApproval, pendingApprovalMessage } from "@/lib/change-request"
import { errorMessage } from "@/lib/errors"
import { k } from "@/lib/i18n"
import {
  useArchiveAssistant,
  useArchiveImpact,
  useDeleteAssistant,
  useUnarchiveAssistant,
} from "../hooks/use-assistants"
import type { Assistant } from "../types"

export function ArchiveControls({
  assistant,
  canArchive = true,
  canDelete,
  onDeleted,
}: {
  assistant: Assistant
  canArchive?: boolean
  canDelete: boolean
  onDeleted: () => void
}) {
  if (!assistant.archived_at) return canArchive ? <ArchiveButton assistant={assistant} /> : null
  return (
    <div className="flex flex-wrap items-center gap-2">
      {canArchive && <UnarchiveButton assistant={assistant} />}
      {canDelete && <DeleteForeverButton assistant={assistant} onDeleted={onDeleted} />}
    </div>
  )
}

function ArchiveButton({ assistant }: { assistant: Assistant }) {
  const { t } = useTranslation()
  const [open, setOpen] = useState(false)
  const [cancelRuns, setCancelRuns] = useState(false)
  const impact = useArchiveImpact(assistant.id, open)
  const archive = useArchiveAssistant()
  const busy = impact.data?.busy_runs ?? 0
  const confirm = async () => {
    try {
      await archive.mutateAsync({ id: assistant.id, cancel_runs: cancelRuns })
    } catch {
      return
    }
    toast.success(t("“{{name}}” arşivlendi. İstediğinde arşivden çıkarabilirsin.", { name: assistant.name }))
    setOpen(false)
  }
  const notes = impact.data
    ? [
        impact.data.tasks > 0 &&
          t("{{count}} görev bu asistanla çalışıyor; görevler durur.", { count: impact.data.tasks }),
        impact.data.delegated_by.length > 0 &&
          t("Alt asistan olarak kullananlar: {{names}}. Onlar bu asistanı çağıramaz.", {
            names: impact.data.delegated_by.join(", "),
          }),
        impact.data.embed_enabled && t("Web sitesine gömülü pencere çalışmayı bırakır."),
        impact.data.api_calls_30d > 0 &&
          t("Son 30 günde API'den {{count}} kez çağrıldı; bu uygulamalar hata alır.", {
            count: impact.data.api_calls_30d,
          }),
      ].filter(Boolean)
    : []
  return (
    <AlertDialog
      open={open}
      onOpenChange={(next) => {
        if (archive.isPending) return
        setOpen(next)
        if (!next) {
          archive.reset()
          setCancelRuns(false)
        }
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
            {t("“{{name}}” arşivlensin mi?", { name: assistant.name })}
          </AlertDialogTitle>
          <AlertDialogDescription>
            {t(
              "Arşivdeki asistan hiçbir yerde çalışmaz (sohbet, API, gömülü pencere, görevler). Konuşmaları okunur kalır, analitik kaydı korunur. İstediğinde arşivden çıkarabilirsin."
            )}
          </AlertDialogDescription>
        </AlertDialogHeader>
        {impact.isPending ? (
          <p className="text-sm text-muted-foreground">{t("Bağlı işler kontrol ediliyor…")}</p>
        ) : (
          notes.length > 0 && (
            <ul className="flex list-disc flex-col gap-1 pl-5 text-sm" aria-label={t("Etkilenecekler")}>
              {notes.map((n) => (
                <li key={String(n)}>{n}</li>
              ))}
            </ul>
          )
        )}
        {busy > 0 && (
          <label className="flex items-start gap-2 rounded-lg border border-warning/30 bg-warning/5 p-3 text-sm">
            <input
              type="checkbox"
              className="mt-0.5 size-4 accent-[var(--primary)]"
              checked={cancelRuns}
              onChange={(e) => setCancelRuns(e.target.checked)}
            />
            <span>
              {t("Asistanın {{count}} süren işi var (kuyrukta, çalışan ya da onay bekleyen). İptal edip arşivle.", {
                count: busy,
              })}
            </span>
          </label>
        )}
        {archive.isError && (
          <p role="alert" className="text-sm text-destructive">
            {errorMessage(archive.error)}
          </p>
        )}
        <AlertDialogFooter>
          <AlertDialogCancel disabled={archive.isPending}>{t("Vazgeç")}</AlertDialogCancel>
          <Button
            onClick={() => void confirm()}
            disabled={archive.isPending || impact.isPending || (busy > 0 && !cancelRuns)}
          >
            {archive.isPending ? t("Arşivleniyor…") : t("Arşivle")}
          </Button>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  )
}

function UnarchiveButton({ assistant }: { assistant: Assistant }) {
  const { t } = useTranslation()
  const unarchive = useUnarchiveAssistant()
  const go = async () => {
    try {
      await unarchive.mutateAsync(assistant.id)
    } catch (e) {
      toast.error(errorMessage(e))
      return
    }
    toast.success(t("“{{name}}” arşivden çıkarıldı; yayın sürümü yeniden çalışıyor.", { name: assistant.name }))
  }
  return (
    <Button variant="outline" onClick={() => void go()} disabled={unarchive.isPending}>
      <ArchiveRestoreIcon aria-hidden /> {t("Arşivden çıkar")}
    </Button>
  )
}

const BLOCKER: Record<string, string> = {
  busy_runs: k("Süren iş: {{value}} koşu"),
  tasks: k("Bağlı görev: {{value}}"),
  delegated_by: k("Alt asistan olarak kullanan: {{value}}"),
}

function DeleteForeverButton({ assistant, onDeleted }: { assistant: Assistant; onDeleted: () => void }) {
  const { t } = useTranslation()
  const [open, setOpen] = useState(false)
  const [typed, setTyped] = useState("")
  const remove = useDeleteAssistant()
  const confirm = async () => {
    let result
    try {
      result = await remove.mutateAsync(assistant.id)
    } catch {
      return
    }
    setOpen(false)
    if (isPendingApproval(result)) {
      toast.info(pendingApprovalMessage())
      return
    }
    toast.success(t("“{{name}}” kalıcı olarak silindi.", { name: assistant.name }))
    onDeleted()
  }
  const blockers =
    remove.error instanceof ApiError && remove.error.code === "assistant_delete_blocked" ? remove.error.details : []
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
            {t("“{{name}}” kalıcı olarak silinsin mi?", { name: assistant.name })}
          </AlertDialogTitle>
          <AlertDialogDescription>
            {t(
              "Geri alınamaz. Asistanın sürümleri, ayarları, değerlendirme setleri ve onunla açılan konuşmalar silinir. Analitikteki koşu kayıtları ve denetim kaydı kalır."
            )}
          </AlertDialogDescription>
        </AlertDialogHeader>
        <TypeToConfirm name={assistant.name} value={typed} onChange={setTyped} disabled={remove.isPending} />
        {remove.isError && (
          <div role="alert" className="flex flex-col gap-1 text-sm text-destructive">
            <p>{errorMessage(remove.error)}</p>
            {blockers.length > 0 && (
              <ul className="list-disc pl-5">
                {blockers.map((b) => (
                  <li key={`${b.field}-${b.issue}`}>
                    {BLOCKER[b.field] ? t(BLOCKER[b.field], { value: b.issue }) : b.issue}
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}
        <AlertDialogFooter>
          <AlertDialogCancel disabled={remove.isPending}>{t("Vazgeç")}</AlertDialogCancel>
          <Button
            variant="destructive"
            onClick={() => void confirm()}
            disabled={remove.isPending || !confirmsName(typed, assistant.name)}
          >
            {remove.isPending ? t("Siliniyor…") : t("Kalıcı olarak sil")}
          </Button>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  )
}
