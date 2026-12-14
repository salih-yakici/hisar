import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import {
  checkText,
  createProfile,
  deleteProfile,
  guardActivityQueryOptions,
  guardFloorQueryOptions,
  guardKeys,
  guardProfilesQueryOptions,
  guardStatusQueryOptions,
  saveFloor,
  setDefaultProfile,
  setProtection,
  updateProfile,
} from "../api"

export const useGuardProfiles = () => useQuery(guardProfilesQueryOptions)
export const useGuardFloor = () => useQuery(guardFloorQueryOptions)
export const useGuardStatus = () => useQuery(guardStatusQueryOptions)
export const useGuardActivity = (days: number) => useQuery(guardActivityQueryOptions(days))

/** Profil, taban ya da kurum anahtarı değişince profiller, taban ve durum (taban anlamsal kategorileri, kurum
 * anahtarı) tazelenir. */
function useGuardMutation<V, R>(fn: (vars: V) => Promise<R>) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: fn,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: guardKeys.all }),
  })
}

export const useCreateProfile = () => useGuardMutation(createProfile)
export const useUpdateProfile = () => useGuardMutation(updateProfile)
export const useDeleteProfile = () => useGuardMutation(deleteProfile)
export const useSetDefaultProfile = () => useGuardMutation(setDefaultProfile)
export const useSaveFloor = () => useGuardMutation(saveFloor)
export const useSetProtection = () => useGuardMutation(setProtection)
export const useCheckText = () => useMutation({ mutationFn: checkText })
