/**
 * Playground'da son seçilen asistan ve onda açık konuşma (sekme belleği): menüden Playground'a dönünce adreste seçim
 * yoksa kalınan yerden açılır. Sekme kapanınca gider; sunucuya gitmez.
 */
import { readSession, writeSession } from "@/lib/session-state"
import { isRecord } from "@/lib/lookup"
import { STORAGE_KEYS } from "@/lib/storage"

const KEY = STORAGE_KEYS.playgroundLast

export interface PlaygroundSelection {
  assistant?: string
  conversation?: string
}

export function rememberPlayground(selection: PlaygroundSelection, owner: string | undefined): void {
  if (selection.assistant)
    writeSession(KEY, { assistant: selection.assistant, conversation: selection.conversation }, owner)
}

/** Adreste asistan yoksa son seçim; varsa adres olduğu gibi (yeni konuşma da bir seçimdir). */
export function restorePlayground(search: PlaygroundSelection, owner: string | undefined): PlaygroundSelection | null {
  if (search.assistant) return null
  const last = readSession<PlaygroundSelection>(KEY, {}, owner, (raw) =>
    isRecord(raw) && typeof raw.assistant === "string"
      ? { assistant: raw.assistant, conversation: typeof raw.conversation === "string" ? raw.conversation : undefined }
      : undefined
  )
  return last.assistant ? last : null
}
