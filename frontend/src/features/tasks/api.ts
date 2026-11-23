import { queryOptions } from "@tanstack/react-query"

import { api } from "@/lib/api-client"
import type { components } from "@/lib/api-types.gen"
import { STALE } from "@/lib/query-timing"

export type Task = components["schemas"]["TaskOut"]
export type TaskInput = components["schemas"]["TaskIn"]
export type TaskRun = components["schemas"]["TaskRunOut"]
export type TaskApproval = components["schemas"]["TaskApprovalOut"]
export type TaskTrigger = components["schemas"]["TaskTriggerOut"]
export type TaskAutonomy = components["schemas"]["TaskAutonomyOut"]
export type TaskAssistant = Pick<
  components["schemas"]["AssistantOut"],
  "id" | "slug" | "name" | "template_slug" | "published_version"
>

const one = (id: string) => `/tasks/${encodeURIComponent(id)}`

export const taskKeys = {
  all: ["tasks"] as const,
  one: (id: string) => ["tasks", id] as const,
  runs: (id: string) => ["tasks", id, "runs"] as const,
  transcript: (id: string, runId: string) => ["tasks", id, "runs", runId, "transcript"] as const,
  assistants: ["tasks", "assistants"] as const,
  approvals: ["tasks", "approvals"] as const,
  autonomy: (id: string) => ["tasks", id, "autonomy"] as const,
  templates: ["tasks", "templates"] as const,
  settings: ["tasks", "settings"] as const,
  weekly: ["tasks", "weekly"] as const,
  memory: (id: string) => ["tasks", id, "memory"] as const,
  limits: ["tasks", "limits"] as const,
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

export type TaskTranscript = components["schemas"]["TaskTranscriptOut"]

/** Koşunun dökümü (GK): yalnızca görevin sahibine. */
export const taskTranscriptQueryOptions = (id: string, runId: string) =>
  queryOptions({
    queryKey: taskKeys.transcript(id, runId),
    queryFn: ({ signal }) => api.get<TaskTranscript>(`${one(id)}/runs/${runId}/transcript`, { signal }),
  })

/** Şablonların önerdiği görev metni (GK): asistan seçilince form dolar. */
export const taskTemplatesQueryOptions = queryOptions({
  queryKey: taskKeys.templates,
  queryFn: ({ signal }) => api.get<components["schemas"]["TemplateOut"][]>("/catalog/assistants", { signal }),
  staleTime: STALE.catalog,
})

/** Onay kutusu (OT O2): kendi görevlerinin onay bekleyen işlemleri. */
export const taskApprovalsQueryOptions = queryOptions({
  queryKey: taskKeys.approvals,
  queryFn: ({ signal }) => api.get<TaskApproval[]>("/tasks/approvals", { signal }),
})

/** Kademe 3'ün kapısı (OT O3): kural, ölçüm, araç sorusu, kimlik. */
export const taskAutonomyQueryOptions = (id: string) =>
  queryOptions({
    queryKey: taskKeys.autonomy(id),
    queryFn: ({ signal }) => api.get<TaskAutonomy>(`${one(id)}/autonomy`, { signal }),
  })

export const createTask = (body: TaskInput) => api.post<Task>("/tasks", body)
export const updateTask = ({ id, ...body }: TaskInput & { id: string }) => api.put<Task>(one(id), body)
export const deleteTask = (id: string) => api.delete<void>(one(id))
export const pauseTask = (id: string) => api.post<Task>(`${one(id)}/pause`)
export const resumeTask = (id: string) => api.post<Task>(`${one(id)}/resume`)
export const runTask = (id: string) => api.post<void>(`${one(id)}/run`)
export const stopAllTasks = () => api.post<components["schemas"]["TasksStoppedOut"]>("/tasks/stop-all")
export const applyTask = (id: string) => api.post<void>(`${one(id)}/apply`)
export const configureTrigger = ({ id, mode }: { id: string; mode: TaskTrigger["mode"] }) =>
  api.post<TaskTrigger>(`${one(id)}/trigger`, { mode })
export type TaskDecision = components["schemas"]["TaskDecisionIn"]
export const decideTaskAction = ({ approval, decision }: { approval: TaskApproval; decision: TaskDecision }) =>
  api.post<void>(
    `/tasks/approvals/${encodeURIComponent(approval.run_id)}/${encodeURIComponent(approval.action_id)}`,
    decision
  )
/** Kademe 3 isteği (dört göz): 202 + değişiklik isteği; başka bir yönetici onaylayınca görev kademe 3 olur. */
export const requestAutonomy = ({ id, note, level = 3 }: { id: string; note?: string; level?: 3 | 4 }) =>
  api.post<unknown>(`${one(id)}/autonomy`, { note: note || null, level })
export type TaskSettings = components["schemas"]["TaskSettingsOut"]
export type TaskWeekly = components["schemas"]["TaskWeeklyOut"]
export type TaskMemory = components["schemas"]["TaskMemoryOut"]
export const taskSettingsQueryOptions = queryOptions({
  queryKey: taskKeys.settings,
  queryFn: ({ signal }) => api.get<TaskSettings>("/tasks/settings", { signal }),
})
export const taskWeeklyQueryOptions = queryOptions({
  queryKey: taskKeys.weekly,
  queryFn: ({ signal }) => api.get<TaskWeekly>("/tasks/weekly", { signal }),
})
export const taskMemoryQueryOptions = (id: string) =>
  queryOptions({
    queryKey: taskKeys.memory(id),
    queryFn: ({ signal }) => api.get<TaskMemory[]>(`${one(id)}/memory`, { signal }),
  })
export const saveTaskSettings = (fullAutonomy: boolean) =>
  api.put<TaskSettings>("/tasks/settings", { full_autonomy: fullAutonomy })
export const stopFullAutonomy = () => api.post<components["schemas"]["TasksStoppedOut"]>("/tasks/full-autonomy/stop")
export const forgetMemory = ({ id, key }: { id: string; key: string }) =>
  api.delete<void>(`${one(id)}/memory/${encodeURIComponent(key)}`)
export type TaskLimits = components["schemas"]["TaskLimitsOut"]
export type TaskLimit = components["schemas"]["TaskLimitOut"]
export const taskLimitsQueryOptions = queryOptions({
  queryKey: taskKeys.limits,
  queryFn: ({ signal }) => api.get<TaskLimits>("/tasks/limits", { signal }),
})
const limit = (key: string) => `/tasks/limits/${encodeURIComponent(key)}`
export const saveTaskLimit = ({ key, value }: { key: string; value: number }) => api.put<void>(limit(key), { value })
export const resetTaskLimit = (key: string) => api.post<void>(`${limit(key)}/reset`, {})
/** Bekleyen kademe 3 isteğini geri çek (yalnızca isteyen; üye de olabilir). */
export const withdrawAutonomy = (requestId: string) =>
  api.post<unknown>(`/change-requests/${encodeURIComponent(requestId)}/withdraw`)
