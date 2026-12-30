import { useEffect } from "react"
import { useTranslation } from "react-i18next"

import { AssistantAvatar } from "@/components/shared/assistant-avatar"
import { ChatConversation } from "@/components/shared/chat/chat-conversation"
import { BudgetNotice } from "@/components/shared/chat/budget-notice"
import { ConversationBar } from "@/components/shared/chat/conversation-bar"
import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { useSessionState } from "@/lib/session-state"
import { useConversationChat, useDeleteAllConversations, useDeleteConversation } from "@/lib/chat/hooks"
import { k } from "@/lib/i18n"
import { DOCUMENT_ASSISTANT } from "@/lib/builtin-assistants"
import { STORAGE_KEYS } from "@/lib/storage"
import { useRunDetailNotice, useTenantLimits } from "@/lib/tenant-limits/hooks"

const EXAMPLES = [k("Bu koleksiyonda hangi dokümanlar var?"), k("En önemli süreleri ve tarihleri özetler misin?")]

/** Asistana sor (1.5): yerleşik doküman asistanı bu koleksiyondan cevap verir; sohbetler geçmişte (ADR-032). */
export function ChatPanel({
  collectionId,
  readyCount,
  notice,
}: {
  collectionId: string
  readyCount: number
  notice?: string
}) {
  const { t } = useTranslation()
  if (readyCount === 0) {
    return (
      <EmptyState
        description={t(
          "Asistan, işlenmiş dokümanlardan cevap verir. Bir doküman hazır olduğunda buradan sorabilirsin."
        )}
      />
    )
  }
  return <CollectionChat key={collectionId} collectionId={collectionId} notice={notice} />
}

function CollectionChat({ collectionId, notice }: { collectionId: string; notice?: string }) {
  const { t } = useTranslation()
  const messageMax = useTenantLimits().chat_message_max_chars // ileti sınırı kurumdan (GSA Kabul 6)
  const runDetailNotice = useRunDetailNotice()
  const target = { kind: "collection", id: collectionId } as const
  // Açık konuşma sekmede kalır: başka sayfaya gidip dönünce aynı konuşma açılır
  const [opened, setOpened] = useSessionState(`${STORAGE_KEYS.collectionConversation}.${collectionId}`, null, (raw) =>
    raw === null || typeof raw === "string" ? raw : undefined
  )
  const chat = useConversationChat(target, opened)
  const { activeId } = chat
  useEffect(() => setOpened(activeId), [activeId, setOpened])
  const remove = useDeleteConversation()
  const removeAll = useDeleteAllConversations()
  return (
    <div className="flex flex-col gap-3">
      <ConversationBar
        conversations={chat.list.data}
        loading={chat.list.isPending}
        error={chat.list.error}
        onRetry={() => void chat.list.refetch()}
        activeId={chat.activeId}
        onOpen={chat.open}
        onNew={chat.startNew}
        onDelete={(id) => remove.mutateAsync(id).then(() => chat.forget(id))}
        onDeleteAll={() => removeAll.mutateAsync().then(() => chat.forget(null))}
      />
      {chat.initialTurns === undefined ? (
        chat.detail.isError ? (
          <ErrorState error={chat.detail.error} onRetry={() => void chat.detail.refetch()} />
        ) : (
          <LoadingSkeleton rows={3} />
        )
      ) : (
        <ChatConversation
          key={chat.chatKey}
          maxChars={messageMax}
          composerNotice={(pending) => <BudgetNotice pending={pending} />}
          initialTurns={chat.initialTurns}
          runKey={`collection.${collectionId}.${activeId ?? "new"}`}
          fresh={chat.fresh}
          onConversation={chat.adopt}
          speaker={{
            name: t("Doküman asistanı"),
            avatar: <AssistantAvatar seed={DOCUMENT_ASSISTANT} name={t("Doküman asistanı")} size="sm" />,
          }}
          pendingLabel={t("Asistan dokümanlarda arıyor…")}
          notice={[notice, runDetailNotice].filter((n): n is string => !!n)}
          feedback={{ canShare: false, give: chat.giveFeedback, withdraw: chat.withdrawFeedback }}
          send={(messages, onProgress, _ids, _action, signal) =>
            chat.send(messages[messages.length - 1].content, onProgress, [], undefined, signal)
          }
          intro={t("Doküman asistanı bu koleksiyonda arar, cevabını kaynak numaralarıyla verir.")}
          examples={EXAMPLES.map((e) => t(e))}
        />
      )}
    </div>
  )
}
