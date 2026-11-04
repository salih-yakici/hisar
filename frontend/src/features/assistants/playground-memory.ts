/**
 * Playground'da son seçilen asistan ve onda açık konuşma (sekme belleği): menüden Playground'a dönünce adreste seçim
 * yoksa kalınan yerden açılır. Sekme kapanınca gider; sunucuya gitmez.
 */
import { readSession, writeSession } from "@/lib/session-state"

const KEY = "playground:son"

export interface PlaygroundSelection {
  assistant?: string
  conversation?: string
}

export function rememberPlayground(selection: PlaygroundSelection): void {
  if (selection.assistant) writeSession(KEY, { assistant: selection.assistant, conversation: selection.conversation })
}

/** Adreste asistan yoksa son seçim; varsa adres olduğu gibi (yeni konuşma da bir seçimdir). */
export function restorePlayground(search: PlaygroundSelection): PlaygroundSelection | null {
  if (search.assistant) return null
  const last = readSession<PlaygroundSelection>(KEY, {})
  return typeof last.assistant === "string"
    ? { assistant: last.assistant, conversation: typeof last.conversation === "string" ? last.conversation : undefined }
    : null
}
