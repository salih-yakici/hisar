import type { ConversationTarget } from "@/lib/chat/api"

/** Sohbet hedefinin adresteki değeri: genel asistan (kurum açıksa). Seçim yazma alanının alt çubuğunda (target-picker). */
export const GENERAL_VALUE = "general"

const COLLECTION_PREFIX = "collection:"

/** URL değeri (`assistant`) ↔ konuşma hedefi: genel | <asistan kimliği> | collection:<kimlik>. */
export function parseTarget(value: string): ConversationTarget {
  if (value === GENERAL_VALUE) return { kind: "general" }
  if (value.startsWith(COLLECTION_PREFIX)) return { kind: "collection", id: value.slice(COLLECTION_PREFIX.length) }
  return { kind: "assistant", id: value }
}

export function valueOf(target: ConversationTarget): string {
  if (target.kind === "general") return GENERAL_VALUE
  return target.kind === "collection" ? `${COLLECTION_PREFIX}${target.id}` : target.id
}
