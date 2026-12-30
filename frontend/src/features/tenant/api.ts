import { queryOptions } from "@tanstack/react-query"

import { api, apiUpload } from "@/lib/api-client"
import type { components } from "@/lib/api-types.gen"
import type { PendingApproval } from "@/lib/change-request"
import type {
  AgentSettings,
  TenantWaitPhrase,
  PublishRules,
  GeneralAssistant,
  GeneralAssistantCollections,
  GeneralAssistantInput,
  ImageInputSetting,
  ImageInputSettingInput,
  QuestionInsights,
  RunDetailSettings,
  RunDetailSettingsInput,
  Sso,
  SsoInput,
  TenantLogo,
  TenantTimezone,
  ToolLimit,
} from "./types"

export const tenantKeys = {
  all: ["tenant"] as const,
  questionInsights: ["tenant", "question-insights"] as const,
  generalAssistant: ["tenant", "general-assistant"] as const,
  generalAssistantCollections: ["tenant", "general-assistant", "collections"] as const,
  agentSettings: ["tenant", "agent-settings"] as const,
  waitPhrases: ["tenant", "wait-phrases"] as const,
  sso: ["tenant", "sso"] as const,
  publishRules: ["tenant", "publish-rules"] as const,
  toolLimits: ["tenant", "tool-limits"] as const,
  runDetail: ["tenant", "run-detail"] as const,
}

export { tenantQueryOptions } from "@/lib/tenant-limits/api"

/** Kurumun saat dilimi (DZ3 A5): görev zamanı, günlük kota, aylık bütçe, analitik gün / saat; null → varsayılan. */
export const saveTimezone = (timezone: string | null) => api.put<TenantTimezone>("/tenants/me/timezone", { timezone })

/** Sohbette resim (GR, K4): `platform.settings.manage`; okuma `/tenants/me` `limits.image_input_allowed`. */
export const setImageInputAllowed = (body: ImageInputSettingInput) =>
  api.put<ImageInputSetting>("/tenants/me/image-input", body)

/** Soru konuları ayarı (ADR-033): owner/admin görür, yalnızca owner değiştirir. */
export const questionInsightsQueryOptions = queryOptions({
  queryKey: tenantKeys.questionInsights,
  queryFn: ({ signal }) => api.get<QuestionInsights>("/tenants/me/question-insights", { signal }),
})

export const setQuestionInsights = (enabled: boolean) =>
  api.put<QuestionInsights>("/tenants/me/question-insights", { enabled })

/** Genel asistan ayarı (ADR-037) ve yetenek anahtarları (GY): herkes görür, `studio.assistants.manage` değiştirir. */
export const generalAssistantQueryOptions = queryOptions({
  queryKey: tenantKeys.generalAssistant,
  queryFn: ({ signal }) => api.get<GeneralAssistant>("/tenants/me/general-assistant", { signal }),
})

export const saveGeneralAssistant = (body: GeneralAssistantInput) =>
  api.put<GeneralAssistant>("/tenants/me/general-assistant", body)

/** İlk kurulum (IKK): ad, kimlik ve simge tek yazımda; kurulum zaten bittiyse 409 `general_setup_done`. */
export const setUpGeneralAssistant = (body: components["schemas"]["GeneralAssistantSetupIn"]) =>
  api.post<GeneralAssistant>("/tenants/me/general-assistant/setup", body)

/** Kurum logosu (IKK, `platform.settings.manage`): PNG, JPEG ya da WebP; yanıtta yeni sürüm. */
export const uploadTenantLogo = (vars: { file: File; onProgress?: (fraction: number) => void }) =>
  apiUpload<TenantLogo>("/tenants/me/logo", vars.file, { method: "PUT", onProgress: vars.onProgress })

export const removeTenantLogo = () => api.delete<void>("/tenants/me/logo")

/** Genel sohbete bağlı koleksiyonlar (GY): yalnızca `studio.assistants.manage` görür ve değiştirir. */
export const generalAssistantCollectionsQueryOptions = queryOptions({
  queryKey: tenantKeys.generalAssistantCollections,
  queryFn: ({ signal }) =>
    api.get<GeneralAssistantCollections>("/tenants/me/general-assistant/collections", { signal }),
})

export const saveGeneralAssistantCollections = (collectionIds: string[]) =>
  api.put<GeneralAssistantCollections>("/tenants/me/general-assistant/collections", {
    collection_ids: collectionIds,
  })

/** Kurum talimatı (docs/19 §3.1): kurumun bütün asistanlarına; herkes görür, owner/admin değiştirir. */
export const agentSettingsQueryOptions = queryOptions({
  queryKey: tenantKeys.agentSettings,
  queryFn: ({ signal }) => api.get<AgentSettings>("/tenants/me/agent-settings", { signal }),
})

export const saveAgentSettings = (instructions: string) =>
  api.put<AgentSettings>("/tenants/me/agent-settings", { instructions })

/** Bekleme ifadeleri (göç 0096): merkezi varsayılan + kurumun kendi ifadesi; herkes görür, owner/admin değiştirir. */
export const waitPhrasesQueryOptions = queryOptions({
  queryKey: tenantKeys.waitPhrases,
  queryFn: ({ signal }) => api.get<TenantWaitPhrase[]>("/tenants/me/wait-phrases", { signal }),
})

export const saveWaitPhrase = ({
  kind,
  status,
  phrases,
}: {
  kind: TenantWaitPhrase["kind"]
  status: TenantWaitPhrase["status"]
  phrases: string[] | null
}) => api.put<TenantWaitPhrase>(`/tenants/me/wait-phrases/${encodeURIComponent(kind)}`, { status, phrases })

export const resetWaitPhrase = (kind: TenantWaitPhrase["kind"]) =>
  api.delete<TenantWaitPhrase>(`/tenants/me/wait-phrases/${encodeURIComponent(kind)}`)

/** Kurum SSO sihirbazı (ADR-034): owner/admin görür; sahibi kurar ve gönderir. Sır hiç dönmez. */
export const ssoQueryOptions = queryOptions({
  queryKey: tenantKeys.sso,
  queryFn: ({ signal }) => api.get<Sso>("/tenants/me/sso", { signal }),
})

export const saveSso = (body: SsoInput) => api.put<Sso>("/tenants/me/sso", body)
export const verifySsoDomain = () => api.post<Sso>("/tenants/me/sso/verify-domain")
export const submitSso = () => api.post<Sso>("/tenants/me/sso/submit")
export const setSsoEnabled = (enabled: boolean) => api.put<Sso>("/tenants/me/sso/enabled", { enabled })
export const withdrawSso = () => api.delete<void>("/tenants/me/sso")

/** Kurumun yayın kuralları (ADR-043): platform kapı koymaz; kurum isterse asgari skor / değerlendirme şartı koyar. */
export const publishRulesQueryOptions = queryOptions({
  queryKey: tenantKeys.publishRules,
  queryFn: ({ signal }) => api.get<PublishRules>("/tenants/me/publish-rules", { signal }),
})

export const savePublishRules = (body: components["schemas"]["PublishRulesIn"]) =>
  api.put<PublishRules | PendingApproval>("/tenants/me/publish-rules", body)

/** Araç kullanım sınırları (DYS): `studio.assistants.manage` okur, `harness.tasks.limits` platform aralığında yazar. */
export const toolLimitsQueryOptions = queryOptions({
  queryKey: tenantKeys.toolLimits,
  queryFn: ({ signal }) => api.get<ToolLimit[]>("/tenants/me/tool-limits", { signal }),
})

export const saveToolLimit = ({ key, value }: { key: string; value: number }) =>
  api.put<void>(`/tenants/me/tool-limits/${encodeURIComponent(key)}`, { value })

export const resetToolLimit = (key: string) =>
  api.post<void>(`/tenants/me/tool-limits/${encodeURIComponent(key)}/reset`, {})

/** Koşu ayrıntısı kaydı (KAY, ADR-112): `analytics.run_detail.settings`; kurulumda kapalıyken açmak 409. */
export const runDetailQueryOptions = queryOptions({
  queryKey: tenantKeys.runDetail,
  queryFn: ({ signal }) => api.get<RunDetailSettings>("/settings/run-detail", { signal }),
})

export const saveRunDetail = (body: RunDetailSettingsInput) => api.put<RunDetailSettings>("/settings/run-detail", body)
