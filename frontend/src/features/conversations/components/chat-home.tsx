import { useEffect, useState, useEffectEvent } from "react"
import { HistoryIcon, PlusIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { AssistantAvatar } from "@/components/shared/assistant-avatar"
import { ChatConversation, type ChatSpeaker, type ChatVoice } from "@/components/shared/chat/chat-conversation"
import { BudgetNotice } from "@/components/shared/chat/budget-notice"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { Button } from "@/components/ui/button"
import { SidePanel, SidePanelDescription, SidePanelHeader, SidePanelTitle } from "@/components/shared/side-panel"
import {
  deleteAttachment,
  targetOf,
  uploadAttachment,
  type Conversation,
  type ConversationTarget,
} from "@/lib/chat/api"
import {
  useConversationChat,
  useDeleteAllConversations,
  useDeleteConversation,
  useMyConversations,
} from "@/lib/chat/hooks"
import { k } from "@/lib/i18n"
import { asString, useSessionState } from "@/lib/session-state"
import type { VoiceTicket } from "@/lib/voice-call/transport"
import { ConversationList } from "./conversation-list"
import { ChatSidebar } from "./chat-sidebar"
import { fold } from "@/features/conversations/fold"
import { GENERAL_VALUE } from "@/features/conversations/target"
import { GENERAL_ASSISTANT, DOCUMENT_ASSISTANT } from "@/lib/builtin-assistants"
import { STORAGE_KEYS } from "@/lib/storage"

const COLLECTION_PREFIX = "collection:"

const GENERAL_EXAMPLES = [
  k("Bu metni daha resmi bir dille yeniden yaz"),
  k("Toplantı notlarımı maddeler hâlinde özetle"),
  k("Bir müşteriye gecikme için özür e-postası taslağı yaz"),
]

/** Genel sohbetin kurum anahtarları (GY; rota `/tenants/me/general-assistant`'dan verir) */
export interface GeneralChatCapabilities {
  code_exec: boolean
  file_upload: boolean
  documents: boolean
}

export interface ChatAssistant {
  id: string
  slug: string
  name: string
  description?: string | null
  avatar?: string | null
  /** Kod çalıştırma açık (ADR-042): eklenen dosyanın ham hâli de kısa süre saklanır */
  code_exec?: boolean
  /** Ses kanalı açık (SES S6): sohbette mikrofon düğmesi */
  voice?: boolean
  /** Açılış soruları (YT3 K7): şablonun örnek soruları, boş sohbette öneri */
  example_questions?: string[]
}

/** URL değeri (`assistant`) ↔ konuşma hedefi: genel | <asistan kimliği> | collection:<kimlik>. */
export function parseTarget(value: string): ConversationTarget {
  if (value === GENERAL_VALUE) return { kind: "general" }
  if (value.startsWith(COLLECTION_PREFIX)) return { kind: "collection", id: value.slice(COLLECTION_PREFIX.length) }
  return { kind: "assistant", id: value }
}

export function valueOf(target: ConversationTarget): string {
  if (target.kind === "general") return GENERAL_VALUE
  return target.kind === "collection" ? `${COLLECTION_PREFIX}${target.id}` : target.id
}

/**
 * Sohbet ekranı (ADR-037): solda kişinin bütün konuşmaları, üstte "kiminle" seçimi, ortada sohbet. Durum URL'de
 * (`ile`, `k`): paylaşılabilir, geri tuşu çalışır. Asistan listesi ve kurum ayarı çağırandan (rota).
 */
export function ChatHome({
  value,
  conversationId,
  onNavigate,
  generalEnabled,
  general,
  assistants,
  notice,
  attachmentMax = 3,
  startVoice,
  voiceRetentionDays = 30,
}: {
  value: string
  conversationId: string | null
  onNavigate: (next: { assistant: string; conversation?: string }) => void
  generalEnabled: boolean
  /** Genel sohbetin yetenekleri; yoksa (okunamadı) dosya eklenmez */
  general?: GeneralChatCapabilities
  assistants: ChatAssistant[]
  /** Soru konuları açıksa çalışana not (ADR-033); genel asistanın soruları saklanmaz, orada gösterilmez */
  notice?: string
  /** İleti başına en çok ek (kurum kısıtı, ADR-038) */
  attachmentMax?: number
  /** Sesli görüşme bileti (SES S6); yalnızca ses kanalı açık asistanda kullanılır */
  startVoice?: (assistantId: string) => Promise<VoiceTicket>
  /** Sesli görüşmenin yazısının saklama süresi (kurum kısıtı, S6b) */
  voiceRetentionDays?: number
}) {
  const { t } = useTranslation()
  const history = useMyConversations()
  const remove = useDeleteConversation()
  const removeAll = useDeleteAllConversations()
  const [historyOpen, setHistoryOpen] = useState(false)
  const target = parseTarget(value)
  const openConversation = (c: Conversation) => {
    onNavigate({ assistant: valueOf(targetOf(c)), conversation: c.id })
    setHistoryOpen(false)
  }
  const startNew = () => onNavigate({ assistant: value })
  const current = target.kind === "assistant" ? assistants.find((a) => a.id === target.id) : undefined
  const speakerName =
    target.kind === "general"
      ? t("Genel asistan")
      : target.kind === "collection"
        ? t("Doküman asistanı")
        : (current?.name ?? t("Asistan"))
  const speakerAvatar = (size: "sm" | "md" | "xl") => (
    <AssistantAvatar
      avatar={current?.avatar}
      seed={
        target.kind === "general"
          ? GENERAL_ASSISTANT
          : target.kind === "collection"
            ? DOCUMENT_ASSISTANT
            : (current?.slug ?? value)
      }
      name={speakerName}
      assistantId={current?.id}
      size={size}
    />
  )
  const collectionName =
    target.kind === "collection"
      ? (history.data?.find((c) => c.target_kind === "collection" && c.target_id === target.id)?.target_name ?? null)
      : null

  const [query, setQuery] = useSessionState(STORAGE_KEYS.chatHistorySearch, "", asString)
  const words = fold(query).split(/\s+/).filter(Boolean)
  const shown = words.length
    ? history.data?.filter((c) => {
        const hay = fold(`${c.title} ${c.target_name ?? ""}`)
        return words.every((w) => hay.includes(w))
      })
    : history.data
  const list =
    words.length && shown?.length === 0 ? (
      <p className="px-2 py-4 text-label text-muted-foreground">
        {t("“{{query}}” ile eşleşen sohbet yok.", { query: query.trim() })}
      </p>
    ) : (
      <ConversationList
        conversations={shown}
        loading={history.isPending}
        error={history.error}
        onRetry={() => void history.refetch()}
        activeId={conversationId}
        onOpen={openConversation}
        onDelete={(id) => remove.mutateAsync(id).then(() => id === conversationId && startNew())}
        onDeleteAll={() => removeAll.mutateAsync().then(startNew)}
      />
    )

  const pick = (next: string) => {
    onNavigate({ assistant: next })
    setHistoryOpen(false)
  }
  const extra =
    target.kind === "collection"
      ? { value, label: t("Koleksiyon: {{name}}", { name: collectionName ?? t("Doküman asistanı") }) }
      : undefined
  const sidebar = (
    <ChatSidebar
      value={value}
      generalEnabled={generalEnabled}
      generalDocuments={general?.documents ?? false}
      assistants={assistants}
      extra={extra}
      onPick={pick}
      onNew={() => {
        startNew()
        setHistoryOpen(false)
      }}
      history={list}
      search={(history.data?.length ?? 0) > 0 ? { value: query, onChange: setQuery } : undefined}
    />
  )

  return (
    // Masaüstünde ekran yüksekliğine sabit: geçmiş ve yazışma ayrı kaydırılır (kabuk başlığı + kenar boşluğu düşülür)
    <div className="grid gap-6 md:h-[calc(100dvh-6.5rem)] md:grid-cols-[17rem_minmax(0,1fr)] lg:h-[calc(100dvh-7.5rem)]">
      <aside aria-label={t("Sohbetler")} className="hidden min-h-0 flex-col md:flex">
        {sidebar}
      </aside>

      <section className="flex min-h-0 min-w-0 flex-col gap-4 md:overflow-y-auto md:pr-1">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex min-w-0 items-center gap-3">
            {speakerAvatar("md")}
            <div className="flex min-w-0 flex-col">
              <h2 className="truncate text-card-title font-semibold">{speakerName}</h2>
              {current?.description && (
                <p className="truncate text-label text-muted-foreground">{current.description}</p>
              )}
            </div>
          </div>
          <div className="flex gap-2 md:hidden">
            <Button variant="outline" size="sm" onClick={startNew}>
              <PlusIcon aria-hidden /> {t("Yeni sohbet")}
            </Button>
            <SidePanel
              plain
              open={historyOpen}
              onOpenChange={setHistoryOpen}
              side="left"
              className="flex w-full flex-col gap-0 sm:max-w-sm"
              trigger={
                <Button variant="outline" size="sm">
                  <HistoryIcon aria-hidden /> {t("Asistanlar ve geçmiş")}
                </Button>
              }
            >
              <SidePanelHeader>
                <SidePanelTitle>{t("Sohbetler")}</SidePanelTitle>
                <SidePanelDescription>
                  {t("Sohbetlerini yalnızca sen görürsün; kurum yöneticisi de göremez.")}
                </SidePanelDescription>
              </SidePanelHeader>
              <div className="flex min-h-0 flex-1 flex-col px-4 pb-4">{sidebar}</div>
            </SidePanel>
          </div>
        </div>

        <TargetChat
          key={value}
          target={target}
          conversationId={conversationId}
          onActive={(id) => onNavigate({ assistant: value, conversation: id })}
          onNew={startNew}
          intro={introOf(t, target, assistants, general?.documents ?? false)}
          examples={target.kind === "general" ? GENERAL_EXAMPLES.map((e) => t(e)) : (current?.example_questions ?? [])}
          notice={target.kind === "general" ? undefined : notice}
          attachmentMax={attachmentMax}
          // Genel hedefte ek ve ham dosya kurum anahtarından: dosya ekleme kapalıysa ek düğmesi yok (GY kabul 1)
          attach={target.kind !== "general" || !!general?.file_upload}
          rawUpload={target.kind === "general" ? !!(general?.code_exec && general.file_upload) : !!current?.code_exec}
          speaker={{ name: speakerName, avatar: speakerAvatar("sm") }}
          voice={
            current?.voice && startVoice
              ? {
                  start: () => startVoice(current.id),
                  orb: speakerAvatar("xl"),
                  note: t(
                    "Sesli görüşme yayındaki sürümle yapılır ve bu sohbete yazılmaz; yazısı denetim için {{days}} gün saklanır, ses saklanmaz.",
                    { days: voiceRetentionDays }
                  ),
                }
              : undefined
          }
        />
      </section>
    </div>
  )
}

function introOf(
  t: (key: string, options?: Record<string, unknown>) => string,
  target: ConversationTarget,
  assistants: ChatAssistant[],
  generalDocuments: boolean
): string {
  if (target.kind === "general") {
    return generalDocuments
      ? t(
          "Genel asistan yazma, özetleme, çeviri ve genel sorularda yardım eder; kurum genel sohbete belge bağladıysa erişebildiklerinde de arar. Bir konuya özel sorular için ilgili asistanı seç."
        )
      : t(
          "Genel asistan yazma, özetleme, çeviri ve genel sorularda yardım eder. Kurumunun dokümanlarına erişmez; kuruma özgü sorular için bir asistan seç."
        )
  }
  if (target.kind === "collection") {
    return t("Doküman asistanı bu koleksiyonda arar, cevabını kaynak numaralarıyla verir.")
  }
  const assistant = assistants.find((a) => a.id === target.id)
  return (
    assistant?.description ||
    t("{{name}}, kurumunun dokümanlarına dayanarak cevap verir.", { name: assistant?.name ?? t("Asistan") })
  )
}

/** Bir hedefin sohbeti. Geçmişten açılan konuşma (`conversationId`) URL'den gelir; yeni açılan konuşma URL'ye
 * yazılır (`onActive`). Hedef değişince çağıran `key` ile yeniden kurar. */
function TargetChat({
  target,
  conversationId,
  onActive,
  onNew,
  intro,
  examples,
  notice,
  attachmentMax,
  attach,
  rawUpload,
  speaker,
  voice,
}: {
  target: ConversationTarget
  conversationId: string | null
  onActive: (id: string) => void
  onNew: () => void
  intro: string
  examples: string[]
  notice?: string
  attachmentMax: number
  /** Dosya eklenebilir mi (genel hedefte kurum anahtarı) */
  attach: boolean
  rawUpload: boolean
  speaker: ChatSpeaker
  voice?: ChatVoice
}) {
  const { t } = useTranslation()
  const chat = useConversationChat(target, conversationId)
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

  if (chat.initialTurns === undefined) {
    return chat.detail.isError ? (
      <ErrorState error={chat.detail.error} onRetry={() => void chat.detail.refetch()} />
    ) : (
      <LoadingSkeleton rows={3} />
    )
  }
  return (
    <ChatConversation
      key={chat.chatKey}
      composerNotice={(pending) => <BudgetNotice pending={pending} />}
      initialTurns={chat.initialTurns}
      // Süren koşu ve yazılmış mesaj sekmede kalır: başka sayfaya gidip dönünce kaldığı yerden
      runKey={`chat.${target.kind === "general" ? "general" : target.id}.${activeId ?? "new"}`}
      onConversation={onActive}
      onNewChat={onNew}
      notice={[
        notice,
        !attach
          ? undefined
          : rawUpload
            ? t(
                "Eklediğin dosyanın metni bu sohbetle saklanır; dosyanın kendisi bu asistanın kod çalıştırması için 24 saat saklanır, sonra silinir."
              )
            : t("Eklediğin dosyanın metni bu sohbetle saklanır; dosyanın kendisi saklanmaz."),
      ]
        .filter(Boolean)
        .join(" ")}
      attachments={
        attach
          ? { upload: (file) => uploadAttachment(file, rawUpload), remove: deleteAttachment, max: attachmentMax }
          : undefined
      }
      speaker={speaker}
      label={t("Mesajın")}
      pendingLabel={target.kind === "general" ? t("Genel asistan yazıyor…") : undefined}
      feedback={{ canShare: target.kind === "assistant", give: chat.giveFeedback, withdraw: chat.withdrawFeedback }}
      send={(messages, onProgress, attachmentIds, action, signal) =>
        chat.send(messages[messages.length - 1].content, onProgress, attachmentIds, action, signal)
      }
      approvals={target.kind === "assistant"}
      voice={voice}
      intro={intro}
      examples={examples}
    />
  )
}
