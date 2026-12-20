import { useId } from "react"
import type { ChangeEvent, KeyboardEvent, ReactNode } from "react"
import { SendIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { AttachPicker, PendingAttachments, type PendingFile } from "@/components/shared/chat/attachment-chips-parts"
import { Button } from "@/components/ui/button"
import { Textarea } from "@/components/ui/textarea"
import { cn } from "cn"
import { StopButton } from "./live-answer"
import type { ChatAttachments } from "./conversation-types"

const CONTENT_MAX = 4000

/**
 * Sohbet yazma alanının içi: yazı kutusu, bekleyen ekler, araç çubuğu (ek, ses, Gönder / Durdur, Yeni sohbet) ve not.
 * `<form>` ve gönderim kararı çağıranda (`ChatConversation`); burası yalnızca gösterir.
 */
export function ChatComposer({
  label,
  draft,
  onDraft,
  onKeyDown,
  pending,
  uploading,
  attachments,
  files,
  onPick,
  onRemove,
  voiceButton,
  onStop,
  onNewChat,
  notice,
  tools,
  framed = false,
}: {
  label: string
  draft: string
  onDraft: (value: string) => void
  onKeyDown: (e: KeyboardEvent<HTMLTextAreaElement>) => void
  pending: boolean
  uploading: boolean
  attachments?: ChatAttachments
  files: PendingFile[]
  onPick: (e: ChangeEvent<HTMLInputElement>) => void
  onRemove: (key: string) => void
  /** Sesli konuşma düğmesi (`useChatVoice`); yoksa boş */
  voiceButton: ReactNode
  onStop: () => void
  /** Verilirse "Yeni sohbet" düğmesi (sohbette tur varken) */
  onNewChat?: () => void
  notice?: string
  /** Alt çubukta ek düğmesinden sonra (Sohbet ekranında "kiminle" seçimi); verilirse ötekiler sağa yaslanır */
  tools?: ReactNode
  /** Yazma alanı çerçeveli kutunun içinde (Sohbet ekranı): yazı kutusunun kendi çerçevesi yok, odak kutuda */
  framed?: boolean
}) {
  const { t } = useTranslation()
  const inputId = useId()
  return (
    <>
      <label htmlFor={inputId} className="sr-only">
        {label}
      </label>
      <Textarea
        id={inputId}
        value={draft}
        maxLength={CONTENT_MAX}
        onChange={(e) => onDraft(e.target.value)}
        onKeyDown={onKeyDown}
        placeholder={t("Sorunu yaz… (Enter gönderir, Shift+Enter yeni satır)")}
        rows={2}
        disabled={pending}
        className={cn(
          "max-h-40",
          framed && "resize-none border-0 bg-transparent px-1 shadow-none focus-visible:ring-0 dark:bg-transparent"
        )}
      />
      {attachments && <PendingAttachments files={files} onRemove={onRemove} />}
      {/* Çerçeveli kutuda tek satır: seçici daralır, Gönder alta kaymaz */}
      <div className={cn("flex items-center gap-2", framed ? "min-w-0" : "flex-wrap")}>
        {attachments && (
          <AttachPicker attachments={attachments} count={files.length} disabled={pending} onPick={onPick} />
        )}
        {tools}
        {tools && <span aria-hidden className="flex-1" />}
        {voiceButton}
        {pending ? (
          <StopButton onStop={onStop} />
        ) : (
          <Button type="submit" className="min-h-11 sm:min-h-9" disabled={uploading || !draft.trim()}>
            <SendIcon aria-hidden />
            {t("Gönder")}
          </Button>
        )}
        {onNewChat && (
          <Button
            type="button"
            variant="ghost"
            disabled={pending}
            onClick={onNewChat}
            // Sohbet ekranında dar ekranda başlıktaki "Yeni sohbet" düğmesi var
            className={cn(framed && "hidden sm:inline-flex")}
          >
            {t("Yeni sohbet")}
          </Button>
        )}
      </div>
      {notice && <p className="text-xs text-muted-foreground">{notice}</p>}
    </>
  )
}
