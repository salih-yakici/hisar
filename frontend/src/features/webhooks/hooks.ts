import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import {
  activateWebhook,
  createWebhook,
  deleteWebhook,
  deliveriesQueryOptions,
  rotateWebhook,
  testWebhook,
  webhookKeys,
  webhooksQueryOptions,
} from "./api"

export const useWebhooks = (enabled = true) => useQuery({ ...webhooksQueryOptions, enabled })
export const useWebhookDeliveries = (id: string, enabled: boolean) =>
  useQuery({ ...deliveriesQueryOptions(id), enabled })

function useWebhookMutation<TVars, TData>(fn: (vars: TVars) => Promise<TData>) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: fn,
    onSettled: () => queryClient.invalidateQueries({ queryKey: webhookKeys.all }),
  })
}

export const useCreateWebhook = () => useWebhookMutation(createWebhook)
export const useDeleteWebhook = () => useWebhookMutation(deleteWebhook)
export const useRotateWebhook = () => useWebhookMutation(rotateWebhook)
export const useActivateWebhook = () => useWebhookMutation(activateWebhook)
export const useTestWebhook = () => useWebhookMutation(testWebhook)
