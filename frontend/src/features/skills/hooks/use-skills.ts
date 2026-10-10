import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import {
  createSkill,
  deleteSkill,
  platformSkillsQueryOptions,
  publishSkill,
  restoreSkill,
  skillKeys,
  skillScanQueryOptions,
  skillUsageQueryOptions,
  skillVersionQueryOptions,
  skillVersionsQueryOptions,
  tenantSkillQueryOptions,
  tenantSkillsQueryOptions,
  updateSkill,
} from "../api"

export const usePlatformSkills = () => useQuery(platformSkillsQueryOptions)
export const useTenantSkills = () => useQuery(tenantSkillsQueryOptions)
export const useTenantSkill = (slug: string) => useQuery(tenantSkillQueryOptions(slug))
export const useSkillVersions = (slug: string) => useQuery(skillVersionsQueryOptions(slug))
export const useSkillVersion = (slug: string, version: number | null) =>
  useQuery({ ...skillVersionQueryOptions(slug, version ?? 0), enabled: version !== null })
export const useSkillScan = (slug: string, enabled = true) => useQuery({ ...skillScanQueryOptions(slug), enabled })
export const useSkillUsage = (slug: string) => useQuery(skillUsageQueryOptions(slug))

/** Her yazma kurum listesini, skill'in kendisini ve asistan formunun listesini tazeler. */
function useSkillMutation<TVars, TData>(fn: (vars: TVars) => Promise<TData>) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: fn,
    onSettled: () =>
      Promise.all([
        queryClient.invalidateQueries({ queryKey: skillKeys.tenant }),
        queryClient.invalidateQueries({ queryKey: skillKeys.available, exact: true }),
      ]),
  })
}

export const useCreateSkill = () => useSkillMutation(createSkill)
export const useUpdateSkill = () => useSkillMutation(updateSkill)
export const useDeleteSkill = () => useSkillMutation(deleteSkill)
export const usePublishSkill = () => useSkillMutation(publishSkill)
export const useRestoreSkill = () => useSkillMutation(restoreSkill)
