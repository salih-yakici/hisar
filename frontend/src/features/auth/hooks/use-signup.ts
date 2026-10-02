import { useMutation, useQueryClient } from "@tanstack/react-query"

import { authKeys, submitSignup } from "../api"

export function useSignup() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: submitSignup,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: authKeys.me }),
  })
}
