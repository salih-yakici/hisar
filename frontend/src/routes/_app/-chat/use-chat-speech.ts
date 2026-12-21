/** Sohbet ekranının ses seçenekleri (GSA Kabul 4–5): mikrofonla yazdırma ve sesli görüşme biletleri. Ses izni
 * (`voice.use`) arayüzde yalnızca göstermek için; yetki ve kurum kuralları sunucuda. */
import { useVoiceSession } from "@/features/assistants/hooks/use-assistants"
import { useMe } from "@/features/auth/hooks/use-me"
import { can } from "@/lib/permissions"
import { useVoiceAvailability } from "@/lib/speech/hooks"

/** `generalVoiceCall`: kurumun genel asistan ayarında "Sesli görüşme" açık (`voice_call`). */
export function useChatSpeech(generalVoiceCall: boolean) {
  const me = useMe()
  const canVoice = can(me, "voice.use")
  // Konuşma tanıma kurulumda açık mı; izni olmayan için sorulmaz
  const availability = useVoiceAvailability(canVoice)
  const session = useVoiceSession()
  return {
    dictation: canVoice && availability.data?.stt === true,
    startVoice: (assistantId: string) => session.mutateAsync({ assistantId }),
    startGeneralVoice: canVoice && generalVoiceCall ? () => session.mutateAsync("general") : undefined,
  }
}
