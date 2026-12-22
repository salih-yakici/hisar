/** Adresteki sohbet durumu (rota arama parametresi) */
export interface ChatLocation {
  assistant: string
  conversation?: string
  /** Kişisel proje (KPA): sayfası ya da sohbeti */
  project?: string
  /** "Tüm projeler" */
  view?: "projects"
}

/** Genel sohbetin kurum anahtarları (GY; rota `/tenants/me/general-assistant`'dan verir) */
export interface GeneralChatCapabilities {
  code_exec: boolean
  file_upload: boolean
  documents: boolean
  /** Genel sohbetin modeli resim görüyor (GR) */
  image_input?: boolean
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
