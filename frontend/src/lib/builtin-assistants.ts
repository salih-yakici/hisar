/** Yerleşik asistanlar (her kurumda hazır gelir; slug sunucuyla aynı). Analitik süzgeci ve listeler buradan. */
import { k } from "@/lib/i18n"

export const BUILTIN_ASSISTANTS = [
  { slug: "general-assistant", key: k("Genel asistan") },
  { slug: "document-assistant", key: k("Doküman asistanı") },
] as const
