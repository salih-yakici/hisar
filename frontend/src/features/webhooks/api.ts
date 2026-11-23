import { queryOptions } from "@tanstack/react-query"

import { api } from "@/lib/api-client"
import type { components } from "@/lib/api-types.gen"

export type Webhook = components["schemas"]["WebhookOut"]
export type WebhookCreated = components["schemas"]["WebhookCreatedOut"]
export type WebhookDelivery = components["schemas"]["WebhookDeliveryOut"]
export type WebhookEvent = components["schemas"]["WebhookIn"]["events"][number]

export const WEBHOOK_EVENTS: WebhookEvent[] = ["run.requires_action", "run.completed", "run.failed"]

const base = "/tenants/me/webhooks"
const one = (id: string) => `${base}/${encodeURIComponent(id)}`

export const webhookKeys = {
  all: ["webhooks"] as const,
  deliveries: (id: string) => ["webhooks", id, "deliveries"] as const,
}

export const webhooksQueryOptions = queryOptions({
  queryKey: webhookKeys.all,
  queryFn: ({ signal }) => api.get<Webhook[]>(base, { signal }),
})

export const deliveriesQueryOptions = (id: string) =>
  queryOptions({
    queryKey: webhookKeys.deliveries(id),
    queryFn: ({ signal }) => api.get<WebhookDelivery[]>(`${one(id)}/deliveries`, { signal }),
  })

/** İmza sırrı yalnızca bu yanıtta (ADR-048). */
export const createWebhook = (body: { url: string; events: WebhookEvent[] }) => api.post<WebhookCreated>(base, body)
export const deleteWebhook = (id: string) => api.delete<void>(one(id))
export const rotateWebhook = (id: string) => api.post<components["schemas"]["WebhookSecretOut"]>(`${one(id)}/rotate`)
export const activateWebhook = (id: string) => api.post<Webhook>(`${one(id)}/activate`)
export const testWebhook = (id: string) => api.post<WebhookDelivery>(`${one(id)}/test`)
