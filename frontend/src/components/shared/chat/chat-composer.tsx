import { useId } from "react"
import type { ChangeEvent, KeyboardEvent, ReactNode } from "react"
import { SendIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { AttachPicker, PendingAttachments, type PendingFile } from "@/components/shared/chat/attachment-chips-parts"
import { Button } from "@/components/ui/button"
import { Textarea } from "@/components/ui/textarea"
import { cn } from "cn"
import { formatNumber } from "@/lib/format"
import { StopButton } from "./live-answer"
import { Dictation, type DictationParts } from "./dictation"
import { StorageNotice } from "./storage-notice"
import type { ChatAttachments } from "./conversation-types"

/** Sayaç, sınırın bu oranından sonra görünür (GSA maket eki: yalnız sınıra yakınken). */
const COUNTER_FROM = 0.9

/** İletinin uzunluğu sunucunun saydığı gibi: kırpılmış metnin kod noktası sayısı (emoji tek karakter). */
export const messageLength = (text: string) => [...text.trim()].length
const NO_DICTATION: DictationParts = { button: null, strip: null }

/**
 * Sohbet yazma alanının içi: yazı kutusu, bekleyen ekler, araç çubuğu (ek, ses, Gönder / Durdur, Yeni sohbet) ve
 * "Verilerin nasıl saklanır" düğmesi.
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
  onDictated,
  maxChars,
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
  /** Saklama ve aydınlatma notları; boşsa ya da yoksa "Verilerin nasıl saklanır" düğmesi yok */
  notice?: readonly string[]
  /** Alt çubukta ek düğmesinden sonra (Sohbet ekranında "kiminle" seçimi); verilirse ötekiler sağa yaslanır */
  tools?: ReactNode
  /** Yazma alanı çerçeveli kutunun içinde (Sohbet ekranı): yazı kutusunun kendi çerçevesi yok, odak kutuda */
  framed?: boolean
  /** Verilirse mikrofonla yazdırma düğmesi (GSA Kabul 4); dökülen metin buraya, gönderilmez */
  onDictated?: (text: string) => void
  /** İletinin en çok uzunluğu (kurum kısıtı `chat_message_max_chars`, GSA Kabul 6); aşınca Gönder kapanır */
  maxChars: number
}) {
  const { t } = useTranslation()
  const inputId = useId()
  const overId = useId()
  // Gönderilen metin kırpılmış hâli: sınır ona bakar (baş / sondaki boşluk sayılmaz)
  const length = messageLength(draft)
  const over = length > maxChars
  const near = !over && length >= maxChars * COUNTER_FROM
  const body = (dictation: DictationParts) => (
    <>
      {dictation.strip}
      <label htmlFor={inputId} className="sr-only">
        {label}
      </label>
      <Textarea
        id={inputId}
        value={draft}
        onChange={(e) => onDraft(e.target.value)}
        onKeyDown={onKeyDown}
        placeholder={t("Sorunu yaz… (Enter gönderir, Shift+Enter yeni satır)")}
        rows={2}
        disabled={pending}
        aria-invalid={over || undefined}
        aria-describedby={over ? overId : undefined}
        // Yazdıkça büyür, ekranın yaklaşık yarısından sonra içinde kayar; yapıştırılan metin kesilmez
        className={cn(
          "max-h-[50dvh] overflow-y-auto",
          framed &&
            "resize-none border-0 bg-transparent px-1 shadow-none focus-visible:ring-0 aria-invalid:ring-0 dark:bg-transparent dark:aria-invalid:ring-0"
        )}
      />
      {over && (
        <p id={overId} role="alert" className="rounded-md bg-destructive/10 px-2.5 py-2 text-label text-destructive">
          {attachments
            ? t("İleti en çok {{max}} karakter olabilir. Metni kısalt ya da dosya olarak ekle.", {
                max: formatNumber(maxChars),
              })
            : t("İleti en çok {{max}} karakter olabilir. Metni kısalt.", { max: formatNumber(maxChars) })}
        </p>
      )}
      {attachments && <PendingAttachments files={files} onRemove={onRemove} />}
      {/* Çerçeveli kutuda düğmeler tek satırda: seçici kalan yeri alır ve daralır; dar ekranda sayaç üstte kendi satırında */}
      <div className="flex flex-wrap items-center gap-2">
        {attachments && (
          <AttachPicker
            attachments={attachments}
            count={files.length}
            disabled={pending}
            onPick={onPick}
            menu={framed}
          />
        )}
        {tools && <div className="flex min-w-0 flex-1 basis-0">{tools}</div>}
        {/* Canlı bölge hep yerinde: sınıra yaklaşınca ve aşınca duyurulur */}
        <span
          aria-live="polite"
          className={cn(
            "shrink-0 text-xs font-semibold whitespace-nowrap tabular-nums empty:hidden",
            framed && "max-sm:order-first max-sm:w-full max-sm:text-right",
            over ? "text-destructive" : "text-warning"
          )}
        >
          {over
            ? t("{{n}} karakter fazla", { n: formatNumber(length - maxChars) })
            : near
              ? t("Kalan {{n}} karakter", { n: formatNumber(maxChars - length) })
              : ""}
        </span>
        {dictation.button}
        {voiceButton}
        {pending ? (
          <StopButton onStop={onStop} />
        ) : (
          <Button type="submit" className="min-h-11 sm:min-h-9" disabled={uploading || !draft.trim() || over}>
            <SendIcon aria-hidden />
            {/* Sohbet ekranında dar ekranda yalnız simge (alt çubuk tek satır); ad ekran okuyucuda kalır */}
            <span className={cn(framed && "max-sm:sr-only")}>{t("Gönder")}</span>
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
      <StorageNotice notes={notice ?? []} />
    </>
  )
  return onDictated ? (
    <Dictation disabled={pending} onText={onDictated}>
      {body}
    </Dictation>
  ) : (
    body(NO_DICTATION)
  )
}
