import { useCallback } from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import {
  applyTask,
  configureTrigger,
  createTask,
  decideTaskAction,
  deleteTask,
  pauseTask,
  resumeTask,
  runTask,
  forgetMemory,
  resetTaskLimit,
  saveTaskLimit,
  taskLimitsQueryOptions,
  requestAutonomy,
  saveTaskSettings,
  stopFullAutonomy,
  taskMemoryQueryOptions,
  taskSettingsQueryOptions,
  taskWeeklyQueryOptions,
  withdrawAutonomy,
  stopAllTasks,
  taskApprovalsQueryOptions,
  taskAutonomyQueryOptions,
  taskAssistantsQueryOptions,
  taskKeys,
  taskQueryOptions,
  taskRunsQueryOptions,
  taskTemplatesQueryOptions,
  taskTranscriptQueryOptions,
  tasksQueryOptions,
  updateTask,
} from "./api"
import { POLL } from "@/lib/query-timing"

const LIVE = new Set(["queued", "running"])
/** Liste: bir görevin son koşusu sürerken 5 sn'de bir yenilenir (rozet kendiliğinden değişir); `idleMs` verilirse
 * boştayken de (portal zili: kendiliğinden duran görev). */
export const useTasks = (idleMs: number | false = false) =>
  useQuery({
    ...tasksQueryOptions,
    refetchInterval: (q) => (q.state.data?.some((x) => LIVE.has(x.last_run_status ?? "")) ? POLL.running : idleMs),
  })
export const useTask = (id: string) => useQuery(taskQueryOptions(id))
/** Görevi yeniden okur (tetik görevi durdurduysa nedeni görünsün). */
export const useRefreshTask = (id: string) => {
  const queryClient = useQueryClient()
  return useCallback(() => void queryClient.invalidateQueries({ queryKey: taskKeys.one(id) }), [queryClient, id])
}
/** Geçmiş: henüz koşu yokken (tetik birkaç saniye sürer) ve koşu bitene kadar 5 sn'de bir; "Şimdi çalıştır"dan sonra
 * yeni koşu gelene dek (`waiting`) 2 sn'de bir yenilenir. */
export const useTaskRuns = (id: string, waiting = false) =>
  useQuery({
    ...taskRunsQueryOptions(id),
    refetchInterval: (q) => {
      if (waiting) return POLL.active
      const runs = q.state.data
      return !runs?.length || runs.some((r) => LIVE.has(r.status)) ? POLL.running : false
    },
  })
/** Koşu sürerken 3 sn'de bir; onay beklerken 15 sn; bitince durur. */
export const useTaskTranscript = (id: string, runId: string) =>
  useQuery({
    ...taskTranscriptQueryOptions(id, runId),
    refetchInterval: (q) => {
      const status = q.state.data?.status
      if (status === "queued" || status === "running" || !status) return POLL.active
      return status === "requires_action" ? POLL.slow : false
    },
  })
export const useTaskTemplates = (enabled: boolean) => useQuery({ ...taskTemplatesQueryOptions, enabled })
export const useTaskAssistants = () => useQuery(taskAssistantsQueryOptions)
export const useTaskAutonomy = (id: string, enabled: boolean) => useQuery({ ...taskAutonomyQueryOptions(id), enabled })
/** Onay kutusu 15 sn'de bir yenilenir (görev arka planda durup onay isteyebilir). */
export const useTaskApprovals = () => useQuery({ ...taskApprovalsQueryOptions, refetchInterval: POLL.slow })

function useTaskMutation<TVars, TData>(fn: (vars: TVars) => Promise<TData>) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: fn,
    onSettled: () => queryClient.invalidateQueries({ queryKey: taskKeys.all }),
  })
}

export const useCreateTask = () => useTaskMutation(createTask)
export const useUpdateTask = () => useTaskMutation(updateTask)
export const useDeleteTask = () => useTaskMutation(deleteTask)
export const usePauseTask = () => useTaskMutation(pauseTask)
export const useResumeTask = () => useTaskMutation(resumeTask)
export const useRunTask = () => useTaskMutation(runTask)
export const useStopAllTasks = () => useTaskMutation(stopAllTasks)
export const useApplyTask = () => useTaskMutation(applyTask)
export const useConfigureTrigger = () => useTaskMutation(configureTrigger)
export const useDecideTaskAction = () => useTaskMutation(decideTaskAction)
export const useRequestAutonomy = () => useTaskMutation(requestAutonomy)
export const useWithdrawAutonomy = () => useTaskMutation(withdrawAutonomy)
export const useTaskSettings = () => useQuery(taskSettingsQueryOptions)
export const useTaskWeekly = () => useQuery(taskWeeklyQueryOptions)
export const useTaskMemory = (id: string) => useQuery(taskMemoryQueryOptions(id))
export const useSaveTaskSettings = () => useTaskMutation(saveTaskSettings)
export const useStopFullAutonomy = () => useTaskMutation(stopFullAutonomy)
export const useForgetMemory = () => useTaskMutation(forgetMemory)
export const useTaskLimits = () => useQuery(taskLimitsQueryOptions)
export const useSaveTaskLimit = () => useTaskMutation(saveTaskLimit)
export const useResetTaskLimit = () => useTaskMutation(resetTaskLimit)
