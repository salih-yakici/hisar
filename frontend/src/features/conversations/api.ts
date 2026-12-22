/** Kişisel projeler (KPA, ADR-110): tipler, sorgu anahtarları, istekler. Proje yalnızca sahibine görünür; başkasının
 * projesi (kurum yöneticisi dahil) 404 `project_not_found`, kurumda kapalıysa 403 `projects_disabled`. */
import { queryOptions } from "@tanstack/react-query"

import { api } from "@/lib/api-client"
import type { components } from "@/lib/api-types.gen"

export type Project = components["schemas"]["ProjectOut"]
export type ProjectIn = components["schemas"]["ProjectIn"]
export type ProjectPatch = components["schemas"]["ProjectPatchIn"]

export const projectKeys = {
  all: ["projects"] as const,
  detail: (id: string) => ["projects", id] as const,
}

/** Kendi projelerin, en son güncellenen önce. */
export const projectsQueryOptions = queryOptions({
  queryKey: projectKeys.all,
  queryFn: ({ signal }) => api.get<Project[]>("/projects", { signal }),
})

export const projectQueryOptions = (id: string) =>
  queryOptions({
    queryKey: projectKeys.detail(id),
    queryFn: ({ signal }) => api.get<Project>(`/projects/${encodeURIComponent(id)}`, { signal }),
  })

/** Idempotency-Key: aynı diyalogdan çift gönderim ikinci proje açmaz (docs/03). */
export const createProject = ({ body, idempotencyKey }: { body: ProjectIn; idempotencyKey: string }) =>
  api.post<Project>("/projects", body, { headers: { "Idempotency-Key": idempotencyKey } })

/** Yalnızca değişen alanlar gider; değişen talimat kayıtta yeniden denetlenir. */
export const updateProject = ({ id, body }: { id: string; body: ProjectPatch }) =>
  api.patch<Project>(`/projects/${encodeURIComponent(id)}`, body)

/** Proje ve sohbetleri silinir (geri alınamaz). */
export const deleteProject = (id: string) => api.delete<void>(`/projects/${encodeURIComponent(id)}`)
