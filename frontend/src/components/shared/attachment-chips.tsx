import { FileTextIcon, LoaderCircleIcon, XIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { Button } from "@/components/ui/button"
import type { AttachmentRef } from "@/lib/conversations"
import { errorMessage } from "@/lib/errors"
import { formatCompact } from "@/lib/format"

/** Sohbete eklenmekte olan dosya (ADR-038): yükleniyor → hazır (metni çıkarıldı) ya da hata. */
export type PendingFile =
  | { key: string; name: string; status: "uploading" }
  | { key: string; name: string; status: "ready"; ref: AttachmentRef }
  | { key: string; name: string; status: "error"; error: unknown }

/** Desteklenen türler (backend `detect`: uzantı + içerik imzası). */
export const ATTACHMENT_ACCEPT = ".pdf,.docx,.xlsx,.pptx,.html,.htm,.md,.txt"

/** Gönderilmeyi bekleyen ekler: ad, durum, kaldır. Veri çekmez. */
export function PendingAttachments({ files, onRemove }: { files: PendingFile[]; onRemove: (key: string) => void }) {
  const { t } = useTranslation()
  if (files.length === 0) return null
  return (
    <ul className="flex flex-wrap gap-2" aria-label={t("Eklenen dosyalar")}>
      {files.map((f) => (
        <li
          key={f.key}
          className="flex max-w-full items-center gap-2 rounded-md border bg-card py-1 pr-1 pl-2 text-[13px]"
          aria-invalid={f.status === "error" || undefined}
        >
          {f.status === "uploading" ? (
            <LoaderCircleIcon aria-hidden className="size-4 shrink-0 animate-spin motion-reduce:animate-none" />
          ) : (
            <FileTextIcon
              aria-hidden
              className={f.status === "error" ? "size-4 shrink-0 text-destructive" : "size-4 shrink-0 text-primary"}
            />
          )}
          <span className="flex min-w-0 flex-col">
            <span className="truncate font-medium">{f.name}</span>
            <span className={f.status === "error" ? "text-xs text-destructive" : "text-xs text-muted-foreground"}>
              {f.status === "uploading"
                ? t("Okunuyor…")
                : f.status === "error"
                  ? errorMessage(f.error)
                  : f.ref.truncated
                    ? t("{{chars}} karakter · sınırda kırpıldı", { chars: formatCompact(f.ref.chars) })
                    : t("{{chars}} karakter", { chars: formatCompact(f.ref.chars) })}
            </span>
          </span>
          <Button
            type="button"
            variant="ghost"
            size="icon"
            className="size-7 shrink-0"
            aria-label={t("{{name}} dosyasını kaldır", { name: f.name })}
            onClick={() => onRemove(f.key)}
          >
            <XIcon aria-hidden />
          </Button>
        </li>
      ))}
    </ul>
  )
}

/** Gönderilmiş iletideki ekler (salt okunur). */
export function SentAttachments({ items }: { items: AttachmentRef[] }) {
  const { t } = useTranslation()
  if (items.length === 0) return null
  return (
    <ul className="flex flex-wrap gap-2" aria-label={t("Ekli dosyalar")}>
      {items.map((a) => (
        <li key={a.id} className="flex items-center gap-1.5 rounded-md bg-muted px-2 py-1 text-xs">
          <FileTextIcon aria-hidden className="size-3.5 text-primary" />
          <span className="max-w-60 truncate">{a.filename}</span>
        </li>
      ))}
    </ul>
  )
}
