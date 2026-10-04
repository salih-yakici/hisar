import { EmptyState } from "@/components/shared/empty-state"
import { ChatConversation } from "@/components/shared/chat-conversation"
import { useAskAssistant } from "../hooks/use-collections"

const EXAMPLES = ["Bu koleksiyonda hangi dokümanlar var?", "En önemli süreleri ve tarihleri özetler misin?"]

/** Asistana sor (1.5): yerleşik doküman asistanı bu koleksiyondan cevap verir. */
export function ChatPanel({ collectionId, readyCount }: { collectionId: string; readyCount: number }) {
  const ask = useAskAssistant()
  if (readyCount === 0) {
    return (
      <EmptyState description="Asistan, işlenmiş dokümanlardan cevap verir. Bir doküman hazır olduğunda buradan sorabilirsin." />
    )
  }
  return (
    <ChatConversation
      key={collectionId}
      send={(messages, onProgress) => ask.mutateAsync({ collectionId, messages, onProgress })}
      intro="Doküman asistanı bu koleksiyonda arar, cevabını kaynak numaralarıyla verir. Dokümanda olmayan bilgiyi uydurmaz."
      examples={EXAMPLES}
    />
  )
}
