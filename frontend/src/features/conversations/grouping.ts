import type { Conversation } from "@/lib/chat/api"
import { k } from "@/lib/i18n"
import { DAY_MS } from "@/lib/query-timing"

export const GROUP_LABELS = {
  today: k("Bugün"),
  yesterday: k("Dün"),
  week: k("Son 7 gün"),
  older: k("Daha eski"),
} as const

export type GroupKey = keyof typeof GROUP_LABELS

const startOfDay = (d: Date) => new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime()

/** Konuşmalar son güncellemeye göre (yerel gün): Bugün / Dün / Son 7 gün / Daha eski. Boş grup dönmez. */
export function groupByDay(
  conversations: Conversation[],
  now = new Date()
): { key: GroupKey; items: Conversation[] }[] {
  const today = startOfDay(now)
  const day = DAY_MS
  const keyOf = (c: Conversation): GroupKey => {
    const t = startOfDay(new Date(c.updated_at))
    if (t >= today) return "today"
    if (t >= today - day) return "yesterday"
    if (t >= today - 6 * day) return "week"
    return "older"
  }
  const order: GroupKey[] = ["today", "yesterday", "week", "older"]
  return order
    .map((key) => ({ key, items: conversations.filter((c) => keyOf(c) === key) }))
    .filter((g) => g.items.length > 0)
}
