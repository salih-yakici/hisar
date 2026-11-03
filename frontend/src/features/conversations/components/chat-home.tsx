import { useEffect, useState } from "react"
import { HistoryIcon, PlusIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { AssistantAvatar } from "@/components/shared/assistant-avatar"
import { ChatConversation, type ChatSpeaker } from "@/components/shared/chat/chat-conversation"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { Button } from "@/components/ui/button"
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle, SheetTrigger } from "@/components/ui/sheet"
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
import { ConversationList } from "./conversation-list"
import { GENERAL_VALUE, TargetPicker } from "./target-picker"

const COLLECTION_PREFIX = "collection:"

const GENERAL_EXAMPLES = [
  k("Bu metni daha resmi bir dille yeniden yaz"),
  k("Toplantı notlarımı maddeler hâlinde özetle"),
  k("Bir müşteriye gecikme için özür e-postası taslağı yaz"),
]

export interface ChatAssistant {
  id: string
  slug: string
  name: string
  description?: string | null
  avatar?: string | null
  /** Kod çalıştırma açık (ADR-042): eklenen dosyanın ham hâli de kısa süre saklanır */
  code_exec?: boolean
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
  assistants,
  notice,
  attachmentMax = 3,
}: {
  value: string
  conversationId: string | null
  onNavigate: (next: { assistant: string; conversation?: string }) => void
  generalEnabled: boolean
  assistants: ChatAssistant[]
  /** Soru konuları açıksa çalışana not (ADR-033); genel asistanın soruları saklanmaz, orada gösterilmez */
  notice?: string
  /** İleti başına en çok ek (kurum kısıtı, ADR-038) */
  attachmentMax?: number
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
  const speakerAvatar = (size: "sm" | "md") => (
    <AssistantAvatar
      avatar={current?.avatar}
      seed={
        target.kind === "general"
          ? "general-assistant"
          : target.kind === "collection"
            ? "document-assistant"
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

  const list = (
    <ConversationList
      conversations={history.data}
      loading={history.isPending}
      error={history.error}
      onRetry={() => void history.refetch()}
      activeId={conversationId}
      onOpen={openConversation}
      onDelete={(id) => remove.mutateAsync(id).then(() => id === conversationId && startNew())}
      onDeleteAll={() => removeAll.mutateAsync().then(startNew)}
    />
  )

  return (
    <div className="grid min-h-0 gap-6 md:grid-cols-[16rem_minmax(0,1fr)]">
      <aside aria-label={t("Sohbet geçmişi")} className="hidden min-h-0 flex-col gap-3 md:flex">
        <Button variant="outline" onClick={startNew} className="justify-start">
          <PlusIcon aria-hidden /> {t("Yeni sohbet")}
        </Button>
        {list}
      </aside>

      <section className="flex min-w-0 flex-col gap-4">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div className="flex min-w-0 items-end gap-3">
            {speakerAvatar("md")}
            <TargetPicker
              value={value}
              onChange={(next) => onNavigate({ assistant: next })}
              generalEnabled={generalEnabled}
              assistants={assistants.map((a) => ({ value: a.id, label: a.name }))}
              extra={
                target.kind === "collection"
                  ? { value, label: t("Koleksiyon: {{name}}", { name: collectionName ?? t("Doküman asistanı") }) }
                  : undefined
              }
            />
          </div>
          <div className="flex gap-2 md:hidden">
            <Button variant="outline" size="sm" onClick={startNew}>
              <PlusIcon aria-hidden /> {t("Yeni sohbet")}
            </Button>
            <Sheet open={historyOpen} onOpenChange={setHistoryOpen}>
              <SheetTrigger asChild>
                <Button variant="outline" size="sm">
                  <HistoryIcon aria-hidden /> {t("Geçmiş")}
                </Button>
              </SheetTrigger>
              <SheetContent side="left" className="flex w-full flex-col gap-0 sm:max-w-sm">
                <SheetHeader>
                  <SheetTitle>{t("Sohbet geçmişi")}</SheetTitle>
                  <SheetDescription>
                    {t("Sohbetlerini yalnızca sen görürsün; kurum yöneticisi de göremez.")}
                  </SheetDescription>
                </SheetHeader>
                <div className="min-h-0 flex-1 px-2">{list}</div>
              </SheetContent>
            </Sheet>
          </div>
        </div>

        <TargetChat
          key={value}
          target={target}
          conversationId={conversationId}
          onActive={(id) => onNavigate({ assistant: value, conversation: id })}
          onNew={startNew}
          intro={introOf(t, target, assistants)}
          examples={target.kind === "general" ? GENERAL_EXAMPLES.map((e) => t(e)) : []}
          notice={target.kind === "general" ? undefined : notice}
          attachmentMax={attachmentMax}
          rawUpload={!!current?.code_exec}
          speaker={{ name: speakerName, avatar: speakerAvatar("sm") }}
        />
      </section>
    </div>
  )
}

function introOf(
  t: (key: string, options?: Record<string, unknown>) => string,
  target: ConversationTarget,
  assistants: ChatAssistant[]
): string {
  if (target.kind === "general") {
    return t(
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
  rawUpload,
  speaker,
}: {
  target: ConversationTarget
  conversationId: string | null
  onActive: (id: string) => void
  onNew: () => void
  intro: string
  examples: string[]
  notice?: string
  attachmentMax: number
  rawUpload: boolean
  speaker: ChatSpeaker
}) {
  const { t } = useTranslation()
  const chat = useConversationChat(target, conversationId)
  const { activeId, open, startNew } = chat

  // URL → sohbet: geçmişten başka konuşma seçildi ya da "Yeni sohbet"
  useEffect(() => {
    if (conversationId === activeId) return
    if (conversationId === null) startNew()
    else open(conversationId)
    // eslint-disable-next-line react-hooks/exhaustive-deps -- yalnızca URL değişince
  }, [conversationId])
  // Sohbet → URL: ilk gönderimde açılan konuşma
  useEffect(() => {
    if (activeId !== null && activeId !== conversationId) onActive(activeId)
    // eslint-disable-next-line react-hooks/exhaustive-deps -- yalnızca yeni konuşma açılınca
  }, [activeId])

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
      initialTurns={chat.initialTurns}
      // Süren koşu ve yazılmış mesaj sekmede kalır: başka sayfaya gidip dönünce kaldığı yerden
      runKey={`sohbet:${target.kind === "general" ? "genel" : target.id}:${activeId ?? "yeni"}`}
      onConversation={onActive}
      onNewChat={onNew}
      notice={[
        notice,
        rawUpload
          ? t(
              "Eklediğin dosyanın metni bu sohbetle saklanır; dosyanın kendisi bu asistanın kod çalıştırması için 24 saat saklanır, sonra silinir."
            )
          : t("Eklediğin dosyanın metni bu sohbetle saklanır; dosyanın kendisi saklanmaz."),
      ]
        .filter(Boolean)
        .join(" ")}
      attachments={{
        upload: (file) => uploadAttachment(file, rawUpload),
        remove: deleteAttachment,
        max: attachmentMax,
      }}
      speaker={speaker}
      label={t("Mesajın")}
      pendingLabel={target.kind === "general" ? t("Genel asistan yazıyor…") : undefined}
      feedback={{ canShare: target.kind === "assistant", give: chat.giveFeedback, withdraw: chat.withdrawFeedback }}
      send={(messages, onProgress, attachmentIds, action, signal) =>
        chat.send(messages[messages.length - 1].content, onProgress, attachmentIds, action, signal)
      }
      approvals={target.kind === "assistant"}
      intro={intro}
      examples={examples}
    />
  )
}
