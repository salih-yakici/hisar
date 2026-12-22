import { useRef, type ChangeEvent, type RefObject } from "react"
import { FileTextIcon, ImageIcon, LoaderCircleIcon, PaperclipIcon, PlusIcon, XIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { Button } from "@/components/ui/button"
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger } from "@/components/ui/dropdown-menu"
import type { AttachmentRef } from "@/lib/chat/api"
import { errorMessage, messageForCode } from "@/lib/errors"
import { formatBytes, formatCompact } from "@/lib/format"
import type { ChatAttachments, ChatImageBlock } from "./conversation-types"

/** Sohbete eklenmekte olan dosya (ADR-038): yükleniyor → hazır (metni çıkarıldı) ya da hata. Resimde (GR) `preview`
 * tarayıcıda okunan `data:` adresi (CSP `img-src 'self' data:`); `blocked`: hedef resim almıyor, yüklenmedi. */
type PendingBase = { key: string; name: string; size?: number; image?: boolean; preview?: string }
export type PendingFile =
  | (PendingBase & { status: "uploading" })
  | (PendingBase & { status: "ready"; ref: AttachmentRef })
  | (PendingBase & { status: "error"; error: unknown })
  | (PendingBase & { status: "blocked"; code: ChatImageBlock })

/** Desteklenen türler (backend `detect`: uzantı + içerik imzası). */
const ATTACHMENT_ACCEPT = ".pdf,.docx,.xlsx,.pptx,.html,.htm,.md,.txt"
/** Resim türleri (GR; backend biçim izin listesi PNG, JPEG, WebP). */
const IMAGE_ACCEPT = ".png,.jpg,.jpeg,.webp"
const IMAGE_EXTENSIONS = IMAGE_ACCEPT.split(",")

/** Resim gibi görünen dosya (tür ya da uzantı); asıl denetim sunucuda. */
export const isImageFile = (file: File) =>
  file.type.startsWith("image/") || IMAGE_EXTENSIONS.some((ext) => file.name.toLowerCase().endsWith(ext))

/** Ek düğmesi: gizli dosya seçici + ataş. Resim türleri yalnızca hedef resim alıyorsa listede. `menu` (Sohbet ekranı,
 * GSA Kabul 3): ataş yerine "+" menüsü, satırı "Dosya veya resim ekle"; kabul listesi ve sınır aynı. */
export function AttachPicker({
  attachments,
  count,
  disabled,
  onPick,
  menu = false,
}: {
  attachments: ChatAttachments
  count: number
  disabled: boolean
  onPick: (e: ChangeEvent<HTMLInputElement>) => void
  menu?: boolean
}) {
  const { t } = useTranslation()
  const input = useRef<HTMLInputElement>(null)
  const images = attachments.images === "allowed"
  const full = count >= attachments.max
  if (menu)
    return (
      <>
        <FileInput input={input} images={images} onPick={onPick} />
        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <Button
              type="button"
              variant="outline"
              size="icon"
              className="size-11 rounded-full sm:size-9"
              aria-label={t("Ekle")}
              disabled={disabled}
            >
              <PlusIcon aria-hidden />
            </Button>
          </DropdownMenuTrigger>
          <DropdownMenuContent side="top" align="start" className="w-72">
            <DropdownMenuItem disabled={full} onSelect={() => input.current?.click()} className="items-start">
              <PaperclipIcon aria-hidden className="mt-0.5" />
              <span className="flex flex-col gap-0.5">
                <span className="font-medium">{images ? t("Dosya veya resim ekle") : t("Dosya ekle")}</span>
                <span className="text-xs text-muted-foreground">
                  {full
                    ? t("En çok {{max}} dosya eklenebilir.", { max: attachments.max })
                    : images
                      ? t("PDF, Word, Excel, PowerPoint, metin · resim: PNG, JPEG, WebP")
                      : t("PDF, Word, Excel, PowerPoint, metin")}
                </span>
              </span>
            </DropdownMenuItem>
            <p className="px-2 pt-1 pb-1.5 text-xs text-muted-foreground">
              {t("Dosyayı sohbete sürükleyip bırakabilirsin de.")}
            </p>
          </DropdownMenuContent>
        </DropdownMenu>
      </>
    )
  return (
    <>
      <FileInput input={input} images={images} onPick={onPick} />
      <Button
        type="button"
        variant="outline"
        size="icon"
        aria-label={images ? t("Dosya veya resim ekle") : t("Dosya ekle")}
        title={
          images
            ? t("Dosya veya resim ekle (PDF, Word, Excel, PowerPoint, metin; resim: PNG, JPEG, WebP; en çok {{max}})", {
                max: attachments.max,
              })
            : t("Dosya ekle (PDF, Word, Excel, PowerPoint, metin; en çok {{max}})", { max: attachments.max })
        }
        disabled={disabled || full}
        onClick={() => input.current?.click()}
      >
        <PaperclipIcon aria-hidden />
      </Button>
    </>
  )
}

/** Gizli dosya seçici: ataş ya da menü satırı tıklar. */
function FileInput({
  input,
  images,
  onPick,
}: {
  input: RefObject<HTMLInputElement | null>
  images: boolean
  onPick: (e: ChangeEvent<HTMLInputElement>) => void
}) {
  return (
    <input
      ref={input}
      type="file"
      multiple
      accept={images ? `${ATTACHMENT_ACCEPT},${IMAGE_ACCEPT}` : ATTACHMENT_ACCEPT}
      className="sr-only"
      tabIndex={-1}
      aria-hidden
      onChange={onPick}
    />
  )
}

function statusText(t: (key: string, options?: Record<string, unknown>) => string, f: PendingFile): string {
  if (f.status === "uploading") return f.image ? t("Yükleniyor…") : t("Okunuyor…")
  if (f.status === "error") return errorMessage(f.error)
  if (f.status === "blocked") return messageForCode(f.code)
  if (f.image || f.ref.image) {
    const note = t("gönderirken küçültülür, konum ve EXIF bilgisi silinir")
    return f.size == null ? note : `${formatBytes(f.size)} · ${note}`
  }
  return f.ref.truncated
    ? t("{{chars}} karakter · sınırda kırpıldı", { chars: formatCompact(f.ref.chars) })
    : t("{{chars}} karakter", { chars: formatCompact(f.ref.chars) })
}

function ChipIcon({ file }: { file: PendingFile }) {
  const failed = file.status === "error" || file.status === "blocked"
  if (file.status === "uploading")
    return <LoaderCircleIcon aria-hidden className="size-4 shrink-0 animate-spin motion-reduce:animate-none" />
  if (file.preview && !failed)
    return <img src={file.preview} alt="" className="size-14 shrink-0 rounded-md border object-cover" />
  const Icon = file.image || (file.status === "ready" && file.ref.image) ? ImageIcon : FileTextIcon
  return <Icon aria-hidden className={failed ? "size-4 shrink-0 text-destructive" : "size-4 shrink-0 text-primary"} />
}

/** Gönderilmeyi bekleyen ekler: ad, durum (resimde önizleme ve boyut), kaldır. Veri çekmez. */
export function PendingAttachments({ files, onRemove }: { files: PendingFile[]; onRemove: (key: string) => void }) {
  const { t } = useTranslation()
  if (files.length === 0) return null
  return (
    <ul className="flex flex-wrap gap-2" aria-label={t("Eklenen dosyalar")}>
      {files.map((f) => {
        const failed = f.status === "error" || f.status === "blocked"
        return (
          <li
            key={f.key}
            className="flex max-w-full items-center gap-2 rounded-md border bg-card py-1 pr-1 pl-2 text-label"
            aria-invalid={failed || undefined}
          >
            <ChipIcon file={f} />
            <span className="flex min-w-0 flex-col">
              <span className="truncate font-medium">{f.name}</span>
              <span className={failed ? "text-xs text-destructive" : "text-xs text-muted-foreground"}>
                {statusText(t, f)}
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
        )
      })}
    </ul>
  )
}

/** Gönderilmiş iletideki ekler (salt okunur): resim (GR) simgeli adıyla, resmin kendisi geçmişte gösterilmez. */
export function SentAttachments({ items }: { items: AttachmentRef[] }) {
  const { t } = useTranslation()
  if (items.length === 0) return null
  return (
    <ul className="flex flex-wrap gap-2" aria-label={t("Ekli dosyalar")}>
      {items.map((a) => {
        const Icon = a.image ? ImageIcon : FileTextIcon
        return (
          <li key={a.id} className="flex items-center gap-1.5 rounded-md bg-muted px-2 py-1 text-xs">
            <Icon aria-hidden className="size-3.5 text-primary" />
            {a.image && <span className="sr-only">{t("Resim:")}</span>}
            <span className="max-w-60 truncate">{a.filename}</span>
          </li>
        )
      })}
    </ul>
  )
}
