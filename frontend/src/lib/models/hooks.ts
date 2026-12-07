/** Model kataloğu hook'ları (React Query). */
import { useQuery } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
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

/** Aynı liste, yükleniyor / hata ayrımıyla (Gelişmiş alanlar: liste yüklenmeden değerlere dokunulmaz, MAY). */
export const useAvailableModelsQuery = () => useQuery(availableModelsQueryOptions)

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
