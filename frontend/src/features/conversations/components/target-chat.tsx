import { useEffect, useEffectEvent } from "react"
import type { ReactNode, Ref } from "react"
import { useTranslation } from "react-i18next"

import { ChatConversation, type ChatSpeaker, type ChatVoice } from "@/components/shared/chat/chat-conversation"
import type { ChatPrompts, ComposerHandle } from "@/components/shared/chat/conversation-types"
import { BudgetNotice } from "@/components/shared/chat/budget-notice"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { deleteAttachment, uploadAttachment, type ConversationTarget } from "@/lib/chat/api"
import { ApiError } from "@/lib/api-error"
import { useConversationChat } from "@/lib/chat/hooks"
import type { ChatImages } from "@/lib/chat/images"
import { useGeneralIdentity, useRunDetailNotice, useTenantLimits } from "@/lib/tenant-limits/hooks"

/** Bir hedefin sohbeti. Geçmişten açılan konuşma (`conversationId`) URL'den gelir; yeni açılan konuşma URL'ye
 * yazılır (`onActive`). Hedef değişince çağıran `key` ile yeniden kurar. */
export function TargetChat({
  target,
  conversationId,
  asked,
  onActive,
  onMissing,
  intro,
  examples,
  notice,
  attachmentMax,
  attach,
  rawUpload,
  images,
  speaker,
  voice,
  welcome,
  tools,
  afterComposer,
  banner,
  onSend,
  dictation,
  prompts,
  composerRef,
}: {
  target: ConversationTarget
  conversationId: string | null
  /** Hedefi kullanıcı bu ekranda seçti (sayfaya dönüş değil): boş sohbet açılır */
  asked?: boolean
  onActive: (id: string) => void
  /** Konuşma bulunamadı (silinmiş); verilmezse hata görünür */
  onMissing?: () => void
  intro: string
  examples: string[]
  notice?: string
  attachmentMax: number
  /** Dosya eklenebilir mi (genel hedefte kurum anahtarı) */
  attach: boolean
  rawUpload: boolean
  images: ChatImages
  speaker: ChatSpeaker
  voice?: ChatVoice
  /** Boş sohbetin karşılama başlığı (ortada yazma alanı düzeni) */
  welcome: ReactNode
  /** Yazma kutusunun altındaki satır ("kiminle" ve düşünme seçimi; projede proje çipi) */
  tools: ReactNode
  /** Boş sohbette yazma alanının altı (projenin sohbetleri, KPA) */
  afterComposer?: ReactNode
  /** Yazma alanının üstünde şerit (kurum projeleri kapattıysa eski proje sohbetinde not, KPA) */
  banner?: ReactNode
  /** İleti gönderilince (proje sayfası yazışma düzenine geçer) */
  onSend?: () => void
  /** Mikrofonla yazdırma düğmesi (GSA Kabul 4) */
  dictation: boolean
  /** Projenin hazır prompt'ları, "+" menüsünde (PPY) */
  prompts?: ChatPrompts
  composerRef?: Ref<ComposerHandle>
}) {
  const { t } = useTranslation()
  const messageMax = useTenantLimits().chat_message_max_chars // ileti sınırı kurumdan (GSA Kabul 6)
  const runDetailNotice = useRunDetailNotice()
  const givenName = useGeneralIdentity().given
  const chat = useConversationChat(target, conversationId, asked)
  const { activeId, open, startNew } = chat

  // URL → sohbet: geçmişten başka konuşma seçildi ya da "Yeni sohbet"
  // Tepkisel girdi yalnızca URL'deki konuşma: activeId, open ve startNew olayın içinde son hâliyle okunur
  // (open / startNew her çizimde yeni fonksiyon; bağımlılık olsalar konuşma her çizimde yeniden açılırdı)
  const followUrl = useEffectEvent((id: string | null) => {
    if (id === activeId) return
    if (id === null) startNew()
    else open(id)
  })
  useEffect(() => followUrl(conversationId), [conversationId])
  // Sohbet → URL: ilk gönderimde açılan konuşma; tepkisel girdi yalnızca açık konuşma
  const writeUrl = useEffectEvent((id: string | null) => {
    if (id !== null && id !== conversationId) onActive(id)
  })
  useEffect(() => writeUrl(activeId), [activeId])

  const { error } = chat.detail
  const missing = !!onMissing && error instanceof ApiError && error.code === "not_found"
  const reportMissing = useEffectEvent(() => onMissing?.())
  useEffect(() => {
    if (missing) reportMissing()
  }, [missing])

  if (chat.initialTurns === undefined) {
    return chat.detail.isError && !missing ? (
      <ErrorState error={chat.detail.error} onRetry={() => void chat.detail.refetch()} />
    ) : (
      <LoadingSkeleton rows={3} />
    )
  }
  return (
    <ChatConversation
      key={chat.chatKey}
      maxChars={messageMax}
      composerNotice={(pending) => (
        <>
          {banner}
          <BudgetNotice pending={pending} />
        </>
      )}
      initialTurns={chat.initialTurns}
      // Süren koşu ve yazılmış mesaj sekmede kalır: başka sayfaya gidip dönünce kaldığı yerden
      runKey={`chat.${target.kind !== "general" ? target.id : target.projectId ? `project-${target.projectId}` : "general"}.${activeId ?? "new"}`}
      fresh={chat.fresh}
      onConversation={chat.adopt}
      notice={[
        notice,
        runDetailNotice,
        !attach
          ? undefined
          : rawUpload
            ? t(
                "Eklediğin dosyanın metni bu sohbetle saklanır; dosyanın kendisi bu asistanın kod çalıştırması için 24 saat saklanır, sonra silinir."
              )
            : t("Eklediğin dosyanın metni bu sohbetle saklanır; dosyanın kendisi saklanmaz."),
        attach && images === "allowed"
          ? t("Eklediğin resim bu sohbetle saklanır, sohbet silinince silinir.")
          : undefined,
      ].filter((n): n is string => !!n)}
      attachments={
        attach
          ? {
              upload: (file) => uploadAttachment(file, rawUpload),
              remove: deleteAttachment,
              max: attachmentMax,
              images,
            }
          : undefined
      }
      speaker={speaker}
      label={t("Mesajın")}
      pendingLabel={
        target.kind !== "general"
          ? undefined
          : givenName
            ? t("{{name}} yazıyor…", { name: givenName })
            : t("Genel asistan yazıyor…")
      }
      feedback={{ canShare: target.kind === "assistant", give: chat.giveFeedback, withdraw: chat.withdrawFeedback }}
      send={(messages, onProgress, attachmentIds, action, signal) => {
        onSend?.()
        return chat.send(messages[messages.length - 1].content, onProgress, attachmentIds, action, signal)
      }}
      approvals={target.kind === "assistant"}
      voice={voice}
      intro={intro}
      examples={examples}
      welcome={welcome}
      composerTools={tools}
      afterComposer={afterComposer}
      dictation={dictation}
      prompts={prompts}
      composerRef={composerRef}
    />
  )
}
