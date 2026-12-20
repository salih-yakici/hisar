/** Sohbet hedefinin boş sohbetteki tanıtım cümlesi (ADR-037; GY belge notu). Sohbet ekranından taşındı (GR). */
import type { ConversationTarget } from "@/lib/chat/api"

type IntroAssistant = { id: string; name: string; description?: string | null }

export function introOf(
  t: (key: string, options?: Record<string, unknown>) => string,
  target: ConversationTarget,
  assistants: IntroAssistant[],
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
