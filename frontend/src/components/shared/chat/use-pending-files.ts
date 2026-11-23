/** Gönderilmeyi bekleyen ekler (ADR-038): yükleme, kaldırma, seçme ve sürükle-bırak. */
import { useState } from "react"
import type { ChangeEvent, DragEvent } from "react"
import type { AttachmentRef } from "@/lib/chat/api"
import type { PendingFile } from "@/components/shared/chat/attachment-chips-parts"
import type { ChatAttachments } from "./conversation-types"

export function usePendingFiles(attachments: ChatAttachments | undefined) {
  const [files, setFiles] = useState<PendingFile[]>([])
  const [dragging, setDragging] = useState(false)

  function add(list: FileList | File[]) {
    if (!attachments) return
    const room = attachments.max - files.length
    for (const file of Array.from(list).slice(0, Math.max(0, room))) {
      const key = `${file.name}-${Date.now()}-${Math.random()}`
      setFiles((cur) => [...cur, { key, name: file.name, status: "uploading" }])
      attachments
        .upload(file)
        .then((ref) =>
          setFiles((cur) => cur.map((f) => (f.key === key ? { key, name: file.name, status: "ready", ref } : f)))
        )
        .catch((e: unknown) =>
          setFiles((cur) => cur.map((f) => (f.key === key ? { key, name: file.name, status: "error", error: e } : f)))
        )
    }
  }

  function remove(key: string) {
    const file = files.find((f) => f.key === key)
    if (file?.status === "ready") void attachments?.remove(file.ref.id).catch(() => undefined)
    setFiles((cur) => cur.filter((f) => f.key !== key))
  }

  return {
    files,
    dragging,
    uploading: files.some((f) => f.status === "uploading"),
    ready: files.flatMap((f) => (f.status === "ready" ? [f.ref] : [])),
    remove,
    clear: () => setFiles([]),
    /** Durdurulan turun ekleri kutuya döner (sunucuda hâlâ gönderilmemiş durumdalar). */
    restore: (refs: AttachmentRef[]) =>
      setFiles(refs.map((ref) => ({ key: ref.id, name: ref.filename, status: "ready", ref }))),
    onPick(e: ChangeEvent<HTMLInputElement>) {
      if (e.target.files) add(e.target.files)
      e.target.value = ""
    },
    dropProps: attachments
      ? {
          onDragOver: (e: DragEvent) => {
            e.preventDefault()
            setDragging(true)
          },
          onDragLeave: () => setDragging(false),
          onDrop: (e: DragEvent) => {
            e.preventDefault()
            setDragging(false)
            add(e.dataTransfer.files)
          },
        }
      : {},
  }
}
