/** Kişisel projeler (KPA, ADR-110; paylaşım Ek 1): tipler, sorgu anahtarları, istekler. Proje sahibine ve paylaştığı
 * kişilere görünür; ötekiler (kurum yöneticisi dahil) 404 `project_not_found`, kurumda kapalıysa 403
 * `projects_disabled`. Yazmalar açılan sürümle (`version`) gider; araya başka değişiklik girdiyse 409
 * `project_conflict`. */
import { queryOptions } from "@tanstack/react-query"

import { api } from "@/lib/api-client"
import type { components } from "@/lib/api-types.gen"

export type Project = components["schemas"]["ProjectOut"]
export type ProjectIn = components["schemas"]["ProjectIn"]
export type ProjectPatch = components["schemas"]["ProjectPatchIn"]
export type ProjectPrompt = components["schemas"]["ProjectPromptOut"]
export type ProjectCard = components["schemas"]["ProjectCardOut"]
export type ProjectShares = components["schemas"]["ProjectSharesOut"]
export type ShareLevel = components["schemas"]["ShareLevel"]
type ProjectSharesIn = components["schemas"]["ProjectSharesIn"]
type ShareCandidates = components["schemas"]["ShareCandidatesOut"]
type SharedProjects = components["schemas"]["SharedProjectsOut"]
type SharedScope = components["schemas"]["SharedScope"]
type ProjectPromptIn = components["schemas"]["ProjectPromptIn"]
type ProjectPromptPatch = components["schemas"]["ProjectPromptPatchIn"]

export const projectKeys = {
  all: ["projects"] as const,
  shared: (scope: SharedScope) => ["projects", "shared", scope] as const,
  detail: (id: string) => ["projects", id] as const,
  shares: (id: string) => ["projects", id, "shares"] as const,
  candidates: (query: string) => ["projects", "candidates", query] as const,
  prompts: (id: string) => ["projects", id, "prompts"] as const,
}

/** Kendi projelerin, en son güncellenen önce. */
export const projectsQueryOptions = queryOptions({
  queryKey: projectKeys.all,
  queryFn: ({ signal }) => api.get<Project[]>("/projects", { signal }),
})

/** Başkalarının projeleri: `shared` sana ya da departmanına açılan, `org` bütün kuruma açılan. İkisinde birden olabilir;
 * kendi projen hiçbirinde yok. */
export const sharedProjectsQueryOptions = (scope: SharedScope) =>
  queryOptions({
    queryKey: projectKeys.shared(scope),
    queryFn: ({ signal }) => api.get<SharedProjects>(`/projects/shared?scope=${scope}`, { signal }),
  })

export const projectQueryOptions = (id: string) =>
  queryOptions({
    queryKey: projectKeys.detail(id),
    queryFn: ({ signal }) => api.get<Project>(`/projects/${encodeURIComponent(id)}`, { signal }),
  })

/** Idempotency-Key: aynı diyalogdan çift gönderim ikinci proje açmaz (docs/03). */
export const createProject = ({ body, idempotencyKey }: { body: ProjectIn; idempotencyKey: string }) =>
  api.post<Project>("/projects", body, { headers: { "Idempotency-Key": idempotencyKey } })

/** Yalnızca değişen alanlar ve açılan sürüm gider; değişen talimat kayıtta yeniden denetlenir. */
export const updateProject = ({ id, body }: { id: string; body: ProjectPatch }) =>
  api.patch<Project>(`/projects/${encodeURIComponent(id)}`, body)

/** Proje ve sahibin sohbetleri silinir (geri alınamaz); paylaşılan kişilerin sohbetleri geçmişlerinde kalır. */
export const deleteProject = (id: string) => api.delete<void>(`/projects/${encodeURIComponent(id)}`)

const sharesPath = (id: string) => `/projects/${encodeURIComponent(id)}/shares`

/** Kiminle paylaşıldığı; yalnızca sahibi okur. Önbellekte kalmaz: her açılışta sunucudan, eski sürümle düzenlenmez. */
export const sharesQueryOptions = (id: string) =>
  queryOptions({
    queryKey: projectKeys.shares(id),
    queryFn: ({ signal }) => api.get<ProjectShares>(sharesPath(id), { signal }),
    gcTime: 0,
  })

/** Listenin tamamı, açılan sürümle: araya değişiklik girdiyse 409 `project_conflict`. */
export const saveShares = (id: string) => (body: ProjectSharesIn) => api.put<ProjectShares>(sharesPath(id), body)

/** Kişi ve departman araması. Aranan metin gövdede: adrese ve erişim günlüğüne yazılmaz (güvenlik şartı 2.9). */
export const shareCandidatesQueryOptions = (query: string) =>
  queryOptions({
    queryKey: projectKeys.candidates(query),
    queryFn: ({ signal }) => api.post<ShareCandidates>("/projects/share-candidates", { query }, { signal }),
  })

/** Paylaşımdan ayrıl: yalnızca doğrudan eklenen kişi (`can_leave`). */
export const leaveProject = (id: string) => api.delete<void>(`${sharesPath(id)}/me`)

const promptsPath = (projectId: string) => `/projects/${encodeURIComponent(projectId)}/prompts`

/** Projenin hazır prompt'ları (PPY), eklenme sırasıyla. */
export const promptsQueryOptions = (projectId: string) =>
  queryOptions({
    queryKey: projectKeys.prompts(projectId),
    queryFn: ({ signal }) => api.get<ProjectPrompt[]>(promptsPath(projectId), { signal }),
  })

export const createPrompt = (projectId: string) => (body: ProjectPromptIn) =>
  api.post<ProjectPrompt>(promptsPath(projectId), body)

/** Yalnızca değişen alanlar ve açılan sürüm gider: değişmeyen metin sonradan düşen sınıra takılmaz. */
export const updatePrompt =
  (projectId: string) =>
  ({ id, body }: { id: string; body: ProjectPromptPatch }) =>
    api.patch<ProjectPrompt>(`${promptsPath(projectId)}/${encodeURIComponent(id)}`, body)

export const deletePrompt = (projectId: string) => (id: string) =>
  api.delete<void>(`${promptsPath(projectId)}/${encodeURIComponent(id)}`)

type ChatPreferences = components["schemas"]["ChatPreferencesOut"]

const chatPreferenceKeys = {
  mine: ["chat-preferences"] as const,
}

/** Kişinin genel sohbet tercihi (GDS): yalnızca kendisinin; `reasoning_effort: null` = kurumun seçimi. */
export const chatPreferencesQueryOptions = queryOptions({
  queryKey: chatPreferenceKeys.mine,
  queryFn: ({ signal }) => api.get<ChatPreferences>("/chat-preferences", { signal }),
})

/** Modelin desteklemediği seviye 422 (`field: reasoning_effort`). */
export const saveChatPreferences = (body: components["schemas"]["ChatPreferencesIn"]) =>
  api.put<ChatPreferences>("/chat-preferences", body)
