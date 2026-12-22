/** Geçmiş panelindeki arama ve konuşma listesi (ADR-037): başlık ve hedef / proje adında Türkçe harf ve aksan duyarsız
 * arama; sil, hepsini sil. Konuşmaları kendisi okur (Sohbet ekranıyla aynı sorgu). */
import { useTranslation } from "react-i18next"

import { Input } from "@/components/ui/input"
import type { Conversation } from "@/lib/chat/api"
import { useDeleteAllConversations, useDeleteConversation, useMyConversations } from "@/lib/chat/hooks"
import { asString, useSessionState } from "@/lib/session-state"
import { STORAGE_KEYS } from "@/lib/storage"
import { fold } from "@/features/conversations/fold"
import { ConversationList } from "./conversation-list"

export function ChatHistory({
  activeId,
  labelOf,
  onOpen,
  onCleared,
}: {
  activeId: string | null
  /** Başlığın altındaki ad (hedef ya da proje) */
  labelOf: (c: Conversation) => string | null
  onOpen: (c: Conversation) => void
  /** Açık konuşma ya da bütün geçmiş silindi: yeni sohbete geçilir */
  onCleared: () => void
}) {
  const { t } = useTranslation()
  const history = useMyConversations()
  const remove = useDeleteConversation()
  const removeAll = useDeleteAllConversations()
  const [query, setQuery] = useSessionState(STORAGE_KEYS.chatHistorySearch, "", asString)
  const words = fold(query).split(/\s+/).filter(Boolean)
  const shown = words.length
    ? history.data?.filter((c) => {
        const hay = fold(`${c.title} ${labelOf(c) ?? ""}`)
        return words.every((w) => hay.includes(w))
      })
    : history.data
  return (
    <>
      {(history.data?.length ?? 0) > 0 && (
        <Input
          type="search"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder={t("Geçmişte ara…")}
          aria-label={t("Sohbet geçmişinde ara")}
          maxLength={100}
          className="h-8 text-label"
        />
      )}
      <div className="-mx-1 min-h-0 flex-1 overflow-y-auto border-t px-1 pt-3">
        {words.length && shown?.length === 0 ? (
          <p className="px-2 py-4 text-label text-muted-foreground">
            {t("“{{query}}” ile eşleşen sohbet yok.", { query: query.trim() })}
          </p>
        ) : (
          <ConversationList
            conversations={shown}
            loading={history.isPending}
            error={history.error}
            onRetry={() => void history.refetch()}
            activeId={activeId}
            onOpen={onOpen}
            onDelete={(id) => remove.mutateAsync(id).then(() => id === activeId && onCleared())}
            onDeleteAll={() => removeAll.mutateAsync().then(onCleared)}
            labelOf={labelOf}
          />
        )}
      </div>
    </>
  )
}
