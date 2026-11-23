import { queryOptions } from "@tanstack/react-query"

import { api, apiText, apiUpload } from "@/lib/api-client"
import type { components } from "@/lib/api-types.gen"
import type { PendingApproval } from "@/lib/change-request"
import type { AccessLevels } from "@/lib/groups"
import type { ChatMessageIn, ChatProgress, ChatReply } from "@/lib/chat/types"
import { streamChat } from "@/lib/chat/api"
import type {
  Assistant,
  AssistantCard,
  AssistantCreateIn,
  AssistantDraft,
  AssistantUpdateIn,
  CollectionChoice,
  Skill,
  Template,
} from "./types"
import { STALE } from "@/lib/query-timing"

export const assistantKeys = {
  all: ["assistants"] as const,
  one: (id: string) => ["assistants", id] as const,
  catalog: ["catalog", "assistants"] as const,
  skills: ["catalog", "skills"] as const,
}

export const skillsQueryOptions = queryOptions({
  queryKey: assistantKeys.skills,
  queryFn: ({ signal }) => api.get<Skill[]>("/catalog/skills", { signal }),
  staleTime: STALE.catalog,
})

/** Ses kanalının ses seçicisi (SES S6): hazır sesler + kurumun onaylı sesleri; ses rolü yoksa boş liste. */
export const assistantVoicesQueryOptions = queryOptions({
  queryKey: ["voice", "voices"] as const,
  queryFn: ({ signal }) =>
    api.get<{ id: string; name: string; kind: string; gender?: string | null }[]>("/voice/voices", { signal }),
  staleTime: STALE.catalog,
})

/** Sesli dene (SES S6): tek kullanımlık görüşme bileti (60 sn); anahtar sunucuda kalır. */
export type VoiceSession = components["schemas"]["SessionOut"]
export const startVoiceSession = (assistantId: string) =>
  api.post<VoiceSession>("/voice/agent/sessions", { assistant_id: assistantId })

export const catalogQueryOptions = queryOptions({
  queryKey: assistantKeys.catalog,
  queryFn: ({ signal }) => api.get<Template[]>("/catalog/assistants", { signal }),
  staleTime: STALE.catalog, // katalog dosyadan; sürüm değişmeden değişmez
})

export const assistantsQueryOptions = queryOptions({
  queryKey: assistantKeys.all,
  queryFn: ({ signal }) => api.get<AssistantCard[]>("/assistants", { signal }),
})

export const assistantQueryOptions = (id: string) =>
  queryOptions({
    queryKey: assistantKeys.one(id),
    queryFn: ({ signal }) => api.get<AssistantCard>(`/assistants/${encodeURIComponent(id)}`, { signal }),
  })

/** Bilgi tabanı seçimi için koleksiyonlar. Anahtar koleksiyon ekranıyla aynı: önbellek ortak. */
export const collectionChoicesQueryOptions = queryOptions({
  queryKey: ["collections"] as const,
  queryFn: ({ signal }) => api.get<CollectionChoice[]>("/collections", { signal }),
})

// --- bağımlılık uyarıları (ADR-049) ---
export type DependencyIssue = components["schemas"]["DependencyIssueOut"]
export type AssistantIssues = components["schemas"]["AssistantIssuesOut"]

export const dependenciesQueryOptions = (id: string) =>
  queryOptions({
    queryKey: [...assistantKeys.one(id), "dependencies"] as const,
    queryFn: ({ signal }) =>
      api.get<DependencyIssue[]>(`/assistants/${encodeURIComponent(id)}/dependencies`, { signal }),
  })

export const dependencyIssuesQueryOptions = queryOptions({
  queryKey: [...assistantKeys.all, "dependency-issues"] as const,
  queryFn: ({ signal }) => api.get<AssistantIssues[]>("/assistants/dependency-issues", { signal }),
})

export const createAssistant = (body: AssistantCreateIn) => api.post<Assistant>("/assistants", body)

export const updateAssistant = ({ id, body }: { id: string; body: AssistantUpdateIn }) =>
  api.put<Assistant>(`/assistants/${encodeURIComponent(id)}`, body)

/** Katalog şablonu olarak dışa aktarma (SD): YAML metni; sürüm yoksa yayındaki, o da yoksa taslak. */
export const exportTemplate = (id: string, version?: number) =>
  apiText(`/assistants/${encodeURIComponent(id)}/template-export${version ? `?version=${version}` : ""}`)

/** Şablon güncellemesi (SK): yeni sürümün farkı (bugünkü taslak ↔ önerilen), taslağa uygula, şimdilik değil. */
export type TemplateUpdate = components["schemas"]["TemplateUpdateOut"]
export const templateUpdateQueryOptions = (id: string) =>
  queryOptions({
    queryKey: [...assistantKeys.one(id), "template-update"] as const,
    queryFn: ({ signal }) =>
      api.get<TemplateUpdate>(`/assistants/${encodeURIComponent(id)}/template-update`, { signal }),
  })
export const applyTemplateUpdate = ({ id, version }: { id: string; version: number }) =>
  api.post<Assistant>(`/assistants/${encodeURIComponent(id)}/template-update`, { version })
export const dismissTemplateUpdate = ({ id, version }: { id: string; version: number }) =>
  api.post<void>(`/assistants/${encodeURIComponent(id)}/template-update/dismiss`, { version })

/** Kalıcı silme yalnızca arşivden; kademeyle silmede dört göz açıksa 202 + istek (onaya gider). */
export const deleteAssistant = (id: string) =>
  api.delete<void | PendingApproval>(`/assistants/${encodeURIComponent(id)}`)
// Arşiv (AR, ADR-074): kalıcı silme yalnızca arşivden
export type ArchiveImpact = components["schemas"]["ArchiveImpactOut"]
export const archiveImpactQueryOptions = (id: string) =>
  queryOptions({
    queryKey: [...assistantKeys.one(id), "archive-impact"] as const,
    queryFn: ({ signal }) => api.get<ArchiveImpact>(`/assistants/${encodeURIComponent(id)}/archive-impact`, { signal }),
  })
export const archiveAssistant = ({ id, cancel_runs }: { id: string; cancel_runs: boolean }) =>
  api.post<void>(`/assistants/${encodeURIComponent(id)}/archive`, { cancel_runs })
export const unarchiveAssistant = (id: string) => api.post<void>(`/assistants/${encodeURIComponent(id)}/unarchive`)

/** Erişim (AY, YT3): dört kademe — kullanır boş = kurumdaki herkes; yalnızca modül izniyle, yayın gerektirmez. */
export const setAssistantAccess = ({ id, levels }: { id: string; levels: AccessLevels }) =>
  api.put<Assistant>(`/assistants/${encodeURIComponent(id)}/access`, {
    allowed_groups: levels.allowed,
    view_groups: levels.view,
    edit_groups: levels.edit,
    delete_groups: levels.delete,
  })

/** Avatar (ADR-039): hazır YZ avatarı, kendi görseli (sunucu 256×256 WebP'ye çevirir) ya da varsayılan. */
export const setAssistantAvatar = ({ id, preset }: { id: string; preset: string }) =>
  api.put<Assistant>(`/assistants/${encodeURIComponent(id)}/avatar`, { preset })
export const uploadAssistantAvatar = ({ id, file }: { id: string; file: File }) =>
  apiUpload<Assistant>(`/assistants/${encodeURIComponent(id)}/avatar/upload`, file)
export const resetAssistantAvatar = (id: string) =>
  api.delete<Assistant>(`/assistants/${encodeURIComponent(id)}/avatar`)

type Progress = { onProgress?: (p: ChatProgress) => void; signal?: AbortSignal }

/** `onProgress` verilirse akış ucu (cevap yazıldıkça); yoksa tek seferlik. */
export const chatWithAssistant = ({
  onProgress,
  signal,
  ...vars
}: { id: string; messages: ChatMessageIn[]; draft?: AssistantDraft; attachmentIds?: string[] } & Progress) => {
  const path = `/assistants/${encodeURIComponent(vars.id)}/chat`
  // Taslak denemesinde ekler (SB): her turda yeniden gönderilir (durumsuz), konuşmaya bağlanmaz
  const body = {
    messages: vars.messages,
    ...(vars.draft ? { draft: vars.draft } : {}),
    ...(vars.draft && vars.attachmentIds?.length ? { attachment_ids: vars.attachmentIds } : {}),
  }
  return onProgress ? streamChat(`${path}/stream`, body, onProgress, signal) : api.post<ChatReply>(path, body)
}

export type EmbedSettings = components["schemas"]["EmbedSettingsOut"]

export const embedQueryOptions = (assistantId: string) =>
  queryOptions({
    queryKey: [...assistantKeys.one(assistantId), "embed"] as const,
    queryFn: ({ signal }) => api.get<EmbedSettings>(`/assistants/${encodeURIComponent(assistantId)}/embed`, { signal }),
  })

/** Portalda pencere önizlemesi: 10 dakikalık oturum, yalnızca portalda çerçevelenir (gömme kapalıyken de). */
export type EmbedPreview = components["schemas"]["EmbedPreviewOut"]
export const createEmbedPreview = (id: string) =>
  api.post<EmbedPreview>(`/assistants/${encodeURIComponent(id)}/embed/preview`)

export const saveEmbed = ({
  id,
  body,
}: {
  id: string
  body: { enabled: boolean; allowed_origins: string[]; write_enabled?: boolean; environment?: "test" | "production" }
}) => api.put<EmbedSettings>(`/assistants/${encodeURIComponent(id)}/embed`, body)

export type McpConnectionChoice = components["schemas"]["McpConnectionOut"]

/** Asistana bağlanabilecek MCP bağlantıları; anahtar MCP ekranıyla aynı (önbellek ortak). */
export const mcpConnectionsQueryOptions = queryOptions({
  queryKey: ["mcp", "connections"] as const,
  queryFn: ({ signal }) => api.get<McpConnectionChoice[]>("/mcp/connections", { signal }),
})

export type McpCard = components["schemas"]["McpCatalogOut"]

/** MCP katalog kartları (şablon hazırlığı: hangi bağlantı hangi skill'le önerilir); anahtar MCP ekranıyla aynı. */
export const mcpCardsQueryOptions = queryOptions({
  queryKey: ["mcp", "catalog"] as const,
  queryFn: ({ signal }) => api.get<McpCard[]>("/mcp/catalog", { signal }),
  staleTime: STALE.catalog,
})

export type AssistantInsights = components["schemas"]["AssistantInsightsOut"]

/** Analitik'in asistan görünümü: slug ile; yerleşik asistanlar (genel, doküman) dahil. */
export const assistantUsageQueryOptions = (slug: string, start: string, end: string) =>
  queryOptions({
    queryKey: ["assistants", "usage", slug, start, end] as const,
    queryFn: ({ signal }) =>
      api.get<AssistantInsights>(
        `/usage/assistants/${encodeURIComponent(slug)}?start=${encodeURIComponent(start)}&end=${encodeURIComponent(end)}`,
        { signal }
      ),
    staleTime: STALE.short,
  })

// --- Yaşam döngüsü (ADR-043): taslak → yayın → sürümler → geri dönüş ---
export type PublishCheck = components["schemas"]["PublishCheckOut"]
export type AssistantVersion = components["schemas"]["AssistantVersionOut"]
export type AssistantVersionDetail = components["schemas"]["AssistantVersionDetailOut"]

export const publishCheckQueryOptions = (id: string) =>
  queryOptions({
    queryKey: [...assistantKeys.one(id), "publish-check"] as const,
    queryFn: ({ signal }) => api.get<PublishCheck>(`/assistants/${encodeURIComponent(id)}/publish-check`, { signal }),
  })

export const versionsQueryOptions = (id: string) =>
  queryOptions({
    queryKey: [...assistantKeys.one(id), "versions"] as const,
    queryFn: ({ signal }) => api.get<AssistantVersion[]>(`/assistants/${encodeURIComponent(id)}/versions`, { signal }),
  })

export const versionQueryOptions = (id: string, version: number) =>
  queryOptions({
    queryKey: [...assistantKeys.one(id), "versions", version] as const,
    queryFn: ({ signal }) =>
      api.get<AssistantVersionDetail>(`/assistants/${encodeURIComponent(id)}/versions/${version}`, { signal }),
    staleTime: STALE.immutable, // sürüm değişmez
  })

export const publishAssistant = ({ id, note, target = "all" }: { id: string; note: string; target?: "all" | "test" }) =>
  api.post<Assistant>(`/assistants/${encodeURIComponent(id)}/publish`, { note, target })

/** Test / üretim ortamları (ADR-047): test sürümünü üretime alma penceresi ve işlemi. */
export const promoteCheckQueryOptions = (id: string) =>
  queryOptions({
    queryKey: [...assistantKeys.one(id), "promote-check"] as const,
    queryFn: ({ signal }) => api.get<PublishCheck>(`/assistants/${encodeURIComponent(id)}/promote-check`, { signal }),
  })

export const promoteAssistant = ({ id }: { id: string }) =>
  api.post<Assistant>(`/assistants/${encodeURIComponent(id)}/promote`)

export const restoreVersion = ({ id, version, note }: { id: string; version: number; note?: string }) =>
  api.post<Assistant>(`/assistants/${encodeURIComponent(id)}/versions/${version}/restore`, note ? { note } : {})
