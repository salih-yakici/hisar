import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import { ApiError } from "@/lib/api-error"
import { createPrompt, deletePrompt, projectKeys, promptsQueryOptions, updatePrompt } from "../api"

/** Projenin hazır prompt'ları (PPY); proje okunmadan (404 olabilir) istek atılmaz. */
export function useProjectPrompts(projectId: string, enabled: boolean) {
  return useQuery({ ...promptsQueryOptions(projectId), enabled })
}

/** Prompt'un sunucudaki güncel hâli (çakışmada); bu sırada silindiyse 404 gibi. */
export function useLoadPrompt(projectId: string) {
  const queryClient = useQueryClient()
  return async (id: string) => {
    const list = await queryClient.fetchQuery({ ...promptsQueryOptions(projectId), staleTime: 0 })
    const latest = list.find((p) => p.id === id)
    if (!latest) throw new ApiError(404, "project_prompt_not_found", null)
    return latest
  }
}

/** Liste her sonuçtan sonra tazelenir: başka sekmede silinen ya da sınır dolduran prompt hatadan sonra görünür olur. */
function usePromptsRefresh(projectId: string) {
  const queryClient = useQueryClient()
  return () => queryClient.invalidateQueries({ queryKey: projectKeys.prompts(projectId) })
}

export function useCreatePrompt(projectId: string) {
  return useMutation({ mutationFn: createPrompt(projectId), onSettled: usePromptsRefresh(projectId) })
}

export function useUpdatePrompt(projectId: string) {
  return useMutation({ mutationFn: updatePrompt(projectId), onSettled: usePromptsRefresh(projectId) })
}

export function useDeletePrompt(projectId: string) {
  return useMutation({ mutationFn: deletePrompt(projectId), onSettled: usePromptsRefresh(projectId) })
}
