import { useId } from "react"
import type { ChangeEvent, KeyboardEvent, ReactNode } from "react"
import { SendIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { AttachPicker, PendingAttachments, type PendingFile } from "@/components/shared/chat/attachment-chips-parts"
import { Button } from "@/components/ui/button"
import { Textarea } from "@/components/ui/textarea"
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
        className="max-h-40"
      />
      {attachments && <PendingAttachments files={files} onRemove={onRemove} />}
      <div className="flex flex-wrap items-center gap-2">
        {attachments && (
          <AttachPicker attachments={attachments} count={files.length} disabled={pending} onPick={onPick} />
        )}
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
          <Button type="button" variant="ghost" disabled={pending} onClick={onNewChat}>
            {t("Yeni sohbet")}
          </Button>
        )}
      </div>
      {notice && <p className="text-xs text-muted-foreground">{notice}</p>}
    </>
  )
}
