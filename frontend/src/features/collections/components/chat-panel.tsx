import { useTranslation } from "react-i18next"

import { EmptyState } from "@/components/shared/empty-state"
import { ChatConversation } from "@/components/shared/chat-conversation"
import { k } from "@/lib/i18n"
import { useAskAssistant } from "../hooks/use-collections"

const EXAMPLES = [k("Bu koleksiyonda hangi dokümanlar var?"), k("En önemli süreleri ve tarihleri özetler misin?")]

/** Asistana sor (1.5): yerleşik doküman asistanı bu koleksiyondan cevap verir. */
export function ChatPanel({ collectionId, readyCount }: { collectionId: string; readyCount: number }) {
  const ask = useAskAssistant()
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
  return (
    <ChatConversation
      key={collectionId}
      send={(messages, onProgress) => ask.mutateAsync({ collectionId, messages, onProgress })}
      intro={t(
        "Doküman asistanı bu koleksiyonda arar, cevabını kaynak numaralarıyla verir. Dokümanda olmayan bilgiyi uydurmaz."
      )}
      examples={EXAMPLES.map((e) => t(e))}
    />
  )
}
