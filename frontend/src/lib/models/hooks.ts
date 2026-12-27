/** Model kataloğu hook'ları (React Query). */
import { useQuery } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { modelsQueryOptions, availableModelsQueryOptions } from "@/lib/models/api"
import type { components } from "@/lib/api-types.gen"
import type { ModelRole, AvailableModel } from "@/lib/models/api"
import { GENERAL_ASSISTANT_ROLE, reasoningSpecFor, type ReasoningSpec } from "@/lib/models/reasoning"
import { apiServices } from "@/lib/models/services"
import { PUBLIC_API_URL } from "@/lib/config"
import { tenantQueryOptions } from "@/lib/tenant-limits/api"

/** Yüklenene kadar ad yok (yanlış ad göstermek yerine boş): çağıran rol etiketini gösterir. */
export function useModelNames(): Partial<Record<ModelRole, string>> {
  const { data } = useQuery(modelsQueryOptions)
  return Object.fromEntries((data ?? []).map((m) => [m.role, m.name]))
}

export function useAvailableModels(): AvailableModel[] {
  return useQuery(availableModelsQueryOptions).data ?? []
}

/** Aynı liste, yükleniyor / hata ayrımıyla (Gelişmiş alanlar: liste yüklenmeden değerlere dokunulmaz, MAY). */
export const useAvailableModelsQuery = () => useQuery(availableModelsQueryOptions)

/** Genel sohbetin modelinin düşünme yeteneği (RE); yoksa ya da bilinmiyorsa null. */
export function useGeneralReasoningSpec(): ReasoningSpec | null {
  const models = useAvailableModelsQuery().data
  return reasoningSpecFor(models, GENERAL_ASSISTANT_ROLE) ?? null
}

/** Asistanın model alanı: rol adı (`models.toml`); ekranda rol değil modelin adı görünür (MAY). */
type AssistantModel = components["schemas"]["DefinitionIO"]["model"]

/** Rol → gösterilen ad (modelin gerçek adı). Liste yüklenirken boş (rol adı gösterilmez); liste alınamazsa ya da
 * rol kurumda yoksa (rol kaldırıldı ya da kapandı) "Kullanılamayan model". */
export function useModelLabel(): (role: AssistantModel) => string {
  const { data, isError } = useQuery(availableModelsQueryOptions)
  const { t } = useTranslation()
  return (role) => {
    if (!data) return isError ? t("Kullanılamayan model") : ""
    return data.find((m) => m.role === role)?.name ?? t("Kullanılamayan model")
  }
}

/** Hizmet kataloğu (MH): üç sorgu birlikte. Sınırlar kurum kısıtlarından okunur, varsayılana düşmez: kurum sorgusu
 * beklerken yükleniyor, hatadaysa hata (şart 3). "Tekrar dene" üçünü de yeniden ister. */
export function useApiServices() {
  const playground = useQuery(modelsQueryOptions)
  const available = useQuery(availableModelsQueryOptions)
  const tenant = useQuery(tenantQueryOptions)
  const queries = [playground, available, tenant]
  const retry = () => queries.forEach((q) => void q.refetch())
  const error = queries.find((q) => q.isError)?.error
  if (error) return { status: "error" as const, error, retry }
  if (!playground.data || !available.data || !tenant.data) return { status: "pending" as const }
  return {
    status: "success" as const,
    services: apiServices(playground.data, available.data, tenant.data.limits, PUBLIC_API_URL),
  }
}
