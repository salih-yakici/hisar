import { useState } from "react"
import { PencilIcon, Trash2Icon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { Button } from "@/components/ui/button"
import { Textarea } from "@/components/ui/textarea"
import { errorMessage } from "@/lib/errors"
import { formatDateTime } from "@/lib/format"
import type { MemoryNote } from "../api"
import { useEditNote, useForgetNote, useMemory } from "../hooks"

/** Bellek notları (AM5): kullanıcının kendi belleği (`assistantId` yok) ya da bir asistanın belleği. */
export function MemoryNotes({ assistantId, emptyText }: { assistantId: string | null; emptyText: string }) {
  const { t } = useTranslation()
  const notes = useMemory(assistantId)
  if (notes.isPending) return <LoadingSkeleton rows={3} />
  if (notes.isError) return <ErrorState error={notes.error} onRetry={() => void notes.refetch()} />
  if (!notes.data.length) return <EmptyState description={emptyText} />
  return (
    <ul className="flex flex-col divide-y rounded-xl border bg-card shadow-xs" aria-label={t("Bellek notları")}>
      {notes.data.map((n) => (
        <NoteRow key={n.key} note={n} assistantId={assistantId} />
      ))}
    </ul>
  )
}

function NoteRow({ note, assistantId }: { note: MemoryNote; assistantId: string | null }) {
  const { t } = useTranslation()
  const edit = useEditNote()
  const forget = useForgetNote()
  const [draft, setDraft] = useState<string | null>(null)
  const save = async () => {
    try {
      await edit.mutateAsync({ assistantId, key: note.key, note: draft ?? "" })
    } catch (e) {
      toast.error(errorMessage(e))
      return
    }
    setDraft(null)
    toast.success(t("Not güncellendi."))
  }
  const remove = async () => {
    try {
      await forget.mutateAsync({ assistantId, key: note.key })
    } catch (e) {
      toast.error(errorMessage(e))
      return
    }
    toast.success(t("Not silindi."))
  }
  if (draft !== null)
    return (
      <li className="flex flex-col gap-2 p-3">
        <Textarea
          aria-label={t("Notu düzelt")}
          rows={2}
          maxLength={2000}
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
        />
        <div className="flex gap-2">
          <Button size="sm" disabled={edit.isPending || !draft.trim()} onClick={() => void save()}>
            {t("Kaydet")}
          </Button>
          <Button size="sm" variant="ghost" onClick={() => setDraft(null)}>
            {t("Vazgeç")}
          </Button>
        </div>
      </li>
    )
  return (
    <li className="flex items-start gap-2 p-3 text-sm">
      <div className="flex min-w-0 flex-1 flex-col gap-0.5">
        <span className="break-words">{note.note}</span>
        <span className="text-xs text-muted-foreground">
          {note.assistant ? `${note.assistant} · ` : ""}
          {formatDateTime(note.updated_at)}
        </span>
      </div>
      <Button size="sm" variant="ghost" onClick={() => setDraft(note.note)} aria-label={t("Notu düzelt")}>
        <PencilIcon aria-hidden />
      </Button>
      <Button
        size="sm"
        variant="ghost"
        disabled={forget.isPending}
        onClick={() => void remove()}
        aria-label={t("Notu sil")}
      >
        <Trash2Icon aria-hidden />
      </Button>
    </li>
  )
}
