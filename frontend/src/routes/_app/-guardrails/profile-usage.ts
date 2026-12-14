/** Profil başına kullanan asistan sayısı (asistan listesinden; arşivdekiler sayılmaz). Profil seçilmemiş asistan kurum
 * varsayılanını kullanır. */
import { hasDefinition, type AssistantCard } from "@/features/assistants/types"

export function profileUsage(assistants: AssistantCard[], defaultId: string | undefined): Record<string, number> {
  const usage: Record<string, number> = {}
  for (const a of assistants) {
    if (!hasDefinition(a) || a.archived_at) continue
    const id = a.definition.guard_profile ?? defaultId
    if (id) usage[id] = (usage[id] ?? 0) + 1
  }
  return usage
}
