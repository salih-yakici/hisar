/** Sohbet kuran rotaların ortak verisi (Sohbet ekranı, proje sayfası): kurum, yayındaki asistanlar, genel asistanın
 * yetenekleri ve ses seçenekleri. Üçü de gelmeden `settings` yok (rota iskelet çizer); kurum ya da asistanlar
 * okunamazsa `error` ve `retry`. */
import { useTranslation } from "react-i18next"

import { useAssistants } from "@/features/assistants/hooks/use-assistants"
import type { ChatSettings } from "@/features/conversations/types"
import { useGeneralAssistant, useTenant } from "@/features/tenant/hooks/use-tenant"
import { generalCapabilities } from "@/features/tenant/schemas"
import { QUESTION_NOTICE } from "@/features/tenant/question-notice"
import { useChatSpeech } from "./use-chat-speech"

type ChatSetup =
  | { status: "pending" }
  | { status: "error"; error: Error; retry: () => void }
  | { status: "ready"; settings: ChatSettings }

export function useChatSetup(): ChatSetup {
  const { t } = useTranslation()
  const tenant = useTenant()
  const assistants = useAssistants()
  // Genel sohbet yetenekleri (GY): okunamazsa ek düğmesi yok (güvenli varsayılan; sunucu da reddeder)
  const general = useGeneralAssistant()
  const speech = useChatSpeech(general.data?.voice_call === true)
  if (tenant.isPending || assistants.isPending || general.isPending) return { status: "pending" }
  if (tenant.isError) return { status: "error", error: tenant.error, retry: () => void tenant.refetch() }
  if (assistants.isError) return { status: "error", error: assistants.error, retry: () => void assistants.refetch() }
  return {
    status: "ready",
    settings: {
      generalEnabled: tenant.data.general_assistant,
      general: general.data
        ? {
            ...generalCapabilities(general.data),
            image_input: !!general.data.image_input,
            reasoning_effort: general.data.reasoning_effort ?? null,
          }
        : undefined,
      // Yalnızca yayındakiler (ADR-043): taslak Sohbet'e çıkmaz
      assistants: assistants.data
        .filter((a) => a.published_version != null)
        .map((a) => ({
          id: a.id,
          slug: a.slug,
          name: a.name,
          description: a.description,
          avatar: a.avatar,
          code_exec: a.code_exec,
          voice: a.voice,
          example_questions: a.example_questions,
          image_input: a.image_input,
        })),
      notice: tenant.data.question_insights ? t(QUESTION_NOTICE) : undefined,
      attachmentMax: tenant.data.limits.chat_attachments_per_message ?? 3,
      startVoice: speech.startVoice,
      startGeneralVoice: speech.startGeneralVoice,
      dictation: speech.dictation,
      voiceRetentionDays: tenant.data.limits.voice_call_retention_days ?? 30,
      // Kurum anahtarı (GR); kısıt gelmezse kapalı sayılır (sunucu da reddeder)
      imageInput: tenant.data.limits.image_input_allowed === 1,
    },
  }
}
