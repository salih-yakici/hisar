import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import { setWebSearchAllowed, webSearchKeys, webSearchSettingsQueryOptions } from "./api"

/** Kurumun web araması ayarı; `enabled` yalnızca kurulumda açıkken ve okuyabilene (asistanı gören). */
export const useWebSearchSettings = (enabled = true) => useQuery({ ...webSearchSettingsQueryOptions, enabled })

export function useSetWebSearchAllowed() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: setWebSearchAllowed,
    onSuccess: (data) => queryClient.setQueryData(webSearchKeys.settings, data),
  })
}
