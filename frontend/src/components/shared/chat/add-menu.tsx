import { useId, useRef, type ChangeEvent, type RefObject } from "react"
import { MessageSquareTextIcon, PaperclipIcon, PlusIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { InlineError } from "@/components/shared/inline-error"
import { Button } from "@/components/ui/button"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuGroup,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { FileInput } from "./attachment-chips-parts"
import type { ChatAttachments, ChatPrompts } from "./conversation-types"

/** Listede yalnızca ilk satır görünür; uzun metnin tamamı sayfaya konmaz. */
const PREVIEW_CHARS = 200
export const promptPreview = (body: string) => body.slice(0, PREVIEW_CHARS)

/** Sohbet ekranının "+" menüsü (GSA Kabul 3, PPY): "Dosya veya resim ekle" ve projenin hazır prompt'ları. Biri yoksa
 * öteki tek başına. Prompt seçilince metni `onPrompt`'a gider (gönderilmez), odak yazma alanına geçer. */
export function AddMenu({
  attachments,
  count,
  disabled,
  onPick,
  prompts,
  onPrompt,
  composer,
}: {
  attachments?: ChatAttachments
  /** Eklenmiş dosya sayısı */
  count: number
  disabled: boolean
  onPick: (e: ChangeEvent<HTMLInputElement>) => void
  prompts?: ChatPrompts
  onPrompt: (body: string) => void
  /** Yazma alanı: prompt seçilince odak buraya */
  composer: RefObject<HTMLTextAreaElement | null>
}) {
  const { t } = useTranslation()
  const input = useRef<HTMLInputElement>(null)
  const picked = useRef(false)
  const images = attachments?.images === "allowed"
  return (
    <>
      {attachments && <FileInput input={input} images={images} onPick={onPick} />}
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
        <DropdownMenuContent
          side="top"
          align="start"
          className="w-80 max-w-[calc(100vw-2rem)]"
          onCloseAutoFocus={(e) => {
            if (!picked.current) return
            picked.current = false
            e.preventDefault()
            composer.current?.focus()
          }}
        >
          {attachments && <FileRow attachments={attachments} count={count} onSelect={() => input.current?.click()} />}
          {attachments && prompts && <DropdownMenuSeparator />}
          {prompts && (
            <PromptRows
              prompts={prompts}
              onSelect={(body) => {
                picked.current = true
                onPrompt(body)
              }}
            />
          )}
        </DropdownMenuContent>
      </DropdownMenu>
    </>
  )
}

function FileRow({
  attachments,
  count,
  onSelect,
}: {
  attachments: ChatAttachments
  count: number
  onSelect: () => void
}) {
  const { t } = useTranslation()
  const images = attachments.images === "allowed"
  const full = count >= attachments.max
  return (
    <>
      <DropdownMenuItem disabled={full} onSelect={onSelect} className="items-start">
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
    </>
  )
}

/** Hazır prompt'lar: yükleniyor, hata (menü açık kalır, yeniden denenir), boş ve dolu. */
function PromptRows({
  prompts: { items, error, onRetry },
  onSelect,
}: {
  prompts: ChatPrompts
  onSelect: (body: string) => void
}) {
  const { t } = useTranslation()
  const labelId = useId()
  return (
    <DropdownMenuGroup aria-labelledby={labelId}>
      <DropdownMenuLabel id={labelId}>{t("Hazır prompt'lar")}</DropdownMenuLabel>
      {items ? (
        items.map((p) => (
          <DropdownMenuItem
            key={p.id}
            textValue={p.name}
            onSelect={() => onSelect(p.body)}
            className="min-h-11 items-start"
          >
            <MessageSquareTextIcon aria-hidden className="mt-0.5" />
            <span className="flex min-w-0 flex-col gap-0.5">
              <span className="truncate font-medium">{p.name}</span>
              <span className="truncate text-xs text-muted-foreground">{promptPreview(p.body)}</span>
            </span>
          </DropdownMenuItem>
        ))
      ) : error ? (
        <>
          <InlineError error={error} className="px-1.5 py-1 text-xs" />
          <DropdownMenuItem
            className="min-h-11 sm:min-h-0"
            onSelect={(e) => {
              e.preventDefault()
              onRetry()
            }}
          >
            {t("Tekrar dene")}
          </DropdownMenuItem>
        </>
      ) : (
        <p role="status" className="px-1.5 pb-1.5 text-xs text-muted-foreground">
          {t("Yükleniyor…")}
        </p>
      )}
      {items?.length === 0 && (
        <p className="px-1.5 pb-1.5 text-xs text-muted-foreground">
          {t("Bu projede hazır prompt yok. Projeyi düzenleyebilenler proje sayfasından ekler.")}
        </p>
      )}
    </DropdownMenuGroup>
  )
}
