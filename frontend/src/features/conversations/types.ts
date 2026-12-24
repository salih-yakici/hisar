import type { ReasoningEffort } from "@/lib/models/reasoning"
import type { VoiceTicket } from "@/lib/voice-call/transport"

/** Tüm projeler sekmeleri (adreste `tab`): kendi projelerin, seninle paylaşılanlar, kuruma açık olanlar */
export const PROJECT_TABS = ["mine", "shared", "org"] as const
export type ProjectTab = (typeof PROJECT_TABS)[number]

/** Adresteki sohbet durumu (rota arama parametresi) */
export interface ChatLocation {
  assistant: string
  conversation?: string
}

/** Genel sohbetin kurum anahtarları (GY; rota `/tenants/me/general-assistant`'dan verir) */
export interface GeneralChatCapabilities {
  code_exec: boolean
  file_upload: boolean
  documents: boolean
  /** Genel sohbetin modeli resim görüyor (GR) */
  image_input?: boolean
  /** Kurumun düşünme seviyesi (RE): kişinin seçiminin ön değeri (GDS); `null` = modelin varsayılanı */
  reasoning_effort: ReasoningEffort | null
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
  /** Yayın sürümünün modeli resim görüyor (GR) */
  image_input?: boolean | null
}

/** Sohbetin kurum ve kişi ayarları (rota okur); Sohbet ekranı ve proje sayfası aynı değerlerle kurulur */
export interface ChatSettings {
  generalEnabled: boolean
  /** Genel sohbetin yetenekleri; yoksa (okunamadı) dosya eklenmez */
  general?: GeneralChatCapabilities
  assistants: ChatAssistant[]
  /** Soru konuları açıksa çalışana not (ADR-033); genel asistanın soruları saklanmaz, orada gösterilmez */
  notice?: string
  /** İleti başına en çok ek (kurum kısıtı, ADR-038) */
  attachmentMax: number
  /** Sesli görüşme bileti (SES S6); yalnızca ses kanalı açık asistanda kullanılır */
  startVoice?: (assistantId: string) => Promise<VoiceTicket>
  /** Genel sohbette sesli görüşme bileti (GSA Kabul 5); yalnızca kurum anahtarı açık ve kişinin ses izni varken verilir */
  startGeneralVoice?: () => Promise<VoiceTicket>
  /** Mikrofonla yazdırma (GSA Kabul 4): ses izni var ve konuşma tanıma kurulumda açık */
  dictation: boolean
  /** Sesli görüşmenin yazısının saklama süresi (kurum kısıtı, S6b) */
  voiceRetentionDays: number
  /** Kurumda sohbette resim açık (GR, `limits.image_input_allowed`) */
  imageInput: boolean
}
