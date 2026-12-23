import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import { conversationKeys, conversationsQueryOptions } from "@/lib/chat/api"
import {
  createProject,
  deleteProject,
  leaveProject,
  projectKeys,
  projectQueryOptions,
  projectsQueryOptions,
  sharedProjectsQueryOptions,
  updateProject,
} from "../api"

export function useProjects() {
  return useQuery(projectsQueryOptions)
}

/** Benimle paylaşılanlar ve kuruma açık projeler; sekme sayıları için ikisi birlikte. Kurumda paylaşım
 * kapalıysa (`project_shares_max = 0`) istek atılmaz. */
export function useSharedProjects(enabled: boolean) {
  return {
    shared: useQuery({ ...sharedProjectsQueryOptions("shared"), enabled }),
    org: useQuery({ ...sharedProjectsQueryOptions("org"), enabled }),
  }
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

/** Artık açılamayan proje (silindi ya da ayrılındı) önbellekten çıkar; geçmiş birlikte tazelenir. */
function useProjectGone(mutationFn: (id: string) => Promise<void>) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn,
    onSuccess: (_, id) => queryClient.removeQueries({ queryKey: projectKeys.detail(id) }),
    onSettled: () =>
      Promise.all([
        queryClient.invalidateQueries({ queryKey: projectKeys.all }),
        queryClient.invalidateQueries({ queryKey: conversationKeys.root }),
      ]),
  })
}

/** Kendi sohbetlerin projeyle birlikte silinir. */
export const useDeleteProject = () => useProjectGone(deleteProject)

/** Sohbetlerin geçmişinde kalır. */
export const useLeaveProject = () => useProjectGone(leaveProject)
