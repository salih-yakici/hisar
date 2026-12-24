/** Sohbet hedefinin boş sohbetteki tanıtım cümlesi (ADR-037); genel asistanda yok (SBN Kabul 4). Ekrandan taşındı (GR). */
import type { ConversationTarget } from "@/lib/chat/api"

type IntroAssistant = { id: string; name: string; description?: string | null }

export function introOf(
  t: (key: string, options?: Record<string, unknown>) => string,
  target: ConversationTarget,
  assistants: IntroAssistant[]
): string {
  if (target.kind === "general") return ""
  if (target.kind === "collection") {
    return t("Doküman asistanı bu koleksiyonda arar, cevabını kaynak numaralarıyla verir.")
  }
  const assistant = assistants.find((a) => a.id === target.id)
  return (
    assistant?.description ||
    t("{{name}}, kurumunun dokümanlarına dayanarak cevap verir.", { name: assistant?.name ?? t("Asistan") })
  )
}
