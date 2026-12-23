import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import { conversationKeys, conversationsQueryOptions } from "@/lib/chat/api"
import {
  createProject,
  deleteProject,
  projectKeys,
  projectQueryOptions,
  projectsQueryOptions,
  updateProject,
} from "../api"

/** Kurumda projeler kapalıysa (`projects_per_user = 0`) istek atılmaz. */
export function useProjects(enabled: boolean) {
  return useQuery({ ...projectsQueryOptions, enabled })
}

export function useProject(id: string, enabled: boolean) {
  return useQuery({ ...projectQueryOptions(id), enabled })
}

/** Projenin sunucudaki güncel hâli (çakışmada; önbellekten değil). */
export function useLoadProject() {
  const queryClient = useQueryClient()
  return (id: string) => queryClient.fetchQuery({ ...projectQueryOptions(id), staleTime: 0 })
}

/** Projenin sohbetleri (`GET /conversations?project_id=`). */
export function useProjectConversations(id: string, enabled: boolean) {
  return useQuery({ ...conversationsQueryOptions({ kind: "general", projectId: id }), enabled })
}

export function useCreateProject() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: createProject,
    onSettled: () => queryClient.invalidateQueries({ queryKey: projectKeys.all }),
  })
}

export function useUpdateProject() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: updateProject,
    onSuccess: (p) => queryClient.setQueryData(projectKeys.detail(p.id), p),
    onSettled: () => queryClient.invalidateQueries({ queryKey: projectKeys.all }),
  })
}

/** Silinen projenin sohbetleri de gider: geçmiş birlikte tazelenir. */
export function useDeleteProject() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: deleteProject,
    onSuccess: (_, id) => queryClient.removeQueries({ queryKey: projectKeys.detail(id) }),
    onSettled: () =>
      Promise.all([
        queryClient.invalidateQueries({ queryKey: projectKeys.all }),
        queryClient.invalidateQueries({ queryKey: conversationKeys.root }),
      ]),
  })
}
