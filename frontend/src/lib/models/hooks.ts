/** Model kataloğu hook'ları (React Query). */
import { useQuery } from "@tanstack/react-query"
import { modelsQueryOptions, availableModelsQueryOptions } from "@/lib/models/api"
import type { components } from "@/lib/api-types.gen"
import type { ModelRole, AvailableModel } from "@/lib/models/api"

/** Yüklenene kadar ad yok (yanlış ad göstermek yerine boş): çağıran rol etiketini gösterir. */
export function useModelNames(): Partial<Record<ModelRole, string>> {
  const { data } = useQuery(modelsQueryOptions)
  return Object.fromEntries((data ?? []).map((m) => [m.role, m.name]))
}

export function useAvailableModels(): AvailableModel[] {
  return useQuery(availableModelsQueryOptions).data ?? []
}

/** Rol → gösterilen ad (modelin gerçek adı); liste yüklenmeden ya da artık olmayan rolde rolün kendisi. */
/** Asistanın model alanı: rol adı (`models.toml`); bilinmeyen rol olduğu gibi gösterilir. */
type AssistantModel = components["schemas"]["DefinitionIO"]["model"]

export function useModelLabel(): (role: AssistantModel) => string {
  const models = useAvailableModels()
  return (role) => models.find((m) => m.role === role)?.name ?? role
}
