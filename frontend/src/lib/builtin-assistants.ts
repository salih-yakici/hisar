/** Yerleşik asistanlar (her kurumda hazır gelir; slug sunucuyla aynı). Analitik süzgeci, sohbet ve listeler buradan. */
import { k } from "@/lib/i18n"

export const GENERAL_ASSISTANT = "general-assistant"
export const DOCUMENT_ASSISTANT = "document-assistant"

export const BUILTIN_ASSISTANTS = [
  { slug: GENERAL_ASSISTANT, key: k("Genel asistan") },
  { slug: DOCUMENT_ASSISTANT, key: k("Doküman asistanı") },
] as const
