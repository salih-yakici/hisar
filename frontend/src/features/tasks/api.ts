import { queryOptions } from "@tanstack/react-query"

import { api } from "@/lib/api-client"
import type { components } from "@/lib/api-types.gen"

export type Task = components["schemas"]["TaskOut"]
export type TaskInput = components["schemas"]["TaskIn"]
export type TaskRun = components["schemas"]["TaskRunOut"]
export type TaskAssistant = Pick<components["schemas"]["AssistantOut"], "id" | "slug" | "name" | "published_version">

const one = (id: string) => `/tasks/${encodeURIComponent(id)}`

export const taskKeys = {
  all: ["tasks"] as const,
  one: (id: string) => ["tasks", id] as const,
  runs: (id: string) => ["tasks", id, "runs"] as const,
  assistants: ["tasks", "assistants"] as const,
}

export const tasksQueryOptions = queryOptions({
  queryKey: taskKeys.all,
  queryFn: ({ signal }) => api.get<Task[]>("/tasks", { signal }),
})
export const taskQueryOptions = (id: string) =>
  queryOptions({ queryKey: taskKeys.one(id), queryFn: ({ signal }) => api.get<Task>(one(id), { signal }) })
export const taskRunsQueryOptions = (id: string) =>
  queryOptions({
    queryKey: taskKeys.runs(id),
    queryFn: ({ signal }) => api.get<TaskRun[]>(`${one(id)}/runs`, { signal }),
  })
/** Görev yalnızca yayındaki asistanla çalışır (OT O1). */
export const taskAssistantsQueryOptions = queryOptions({
  queryKey: taskKeys.assistants,
  queryFn: ({ signal }) => api.get<TaskAssistant[]>("/assistants", { signal }),
  select: (list) => list.filter((a) => a.published_version != null),
})

export const createTask = (body: TaskInput) => api.post<Task>("/tasks", body)
export const updateTask = ({ id, ...body }: TaskInput & { id: string }) => api.put<Task>(one(id), body)
export const deleteTask = (id: string) => api.delete<void>(one(id))
export const pauseTask = (id: string) => api.post<Task>(`${one(id)}/pause`)
export const resumeTask = (id: string) => api.post<Task>(`${one(id)}/resume`)
export const runTask = (id: string) => api.post<void>(`${one(id)}/run`)
export const stopAllTasks = () => api.post<{ count: number }>("/tasks/stop-all")
