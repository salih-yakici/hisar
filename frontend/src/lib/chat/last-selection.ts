/**
 * Son seçilen asistan ve onda açık konuşma (sekme belleği): menüden sayfaya dönünce adreste seçim yoksa kalınan yerden
 * açılır. Sayfa kendi depolama anahtarını verir. Sekme kapanınca gider; sunucuya gitmez.
 */
import { readSession, writeSession } from "@/lib/session-state"
import { isRecord } from "@/lib/lookup"

export interface ChatSelection {
  assistant?: string
  conversation?: string
}

export function rememberSelection(key: string, selection: ChatSelection, owner: string | undefined): void {
  if (selection.assistant)
    writeSession(key, { assistant: selection.assistant, conversation: selection.conversation }, owner)
}

/** Adreste asistan yoksa son seçim; varsa adres olduğu gibi (yeni konuşma da bir seçimdir). */
export function restoreSelection(key: string, search: ChatSelection, owner: string | undefined): ChatSelection | null {
  if (search.assistant) return null
  const last = readSession<ChatSelection>(key, {}, owner, (raw) =>
    isRecord(raw) && typeof raw.assistant === "string"
      ? { assistant: raw.assistant, conversation: typeof raw.conversation === "string" ? raw.conversation : undefined }
      : undefined
  )
  return last.assistant ? last : null
}
