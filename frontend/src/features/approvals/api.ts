import { queryOptions } from "@tanstack/react-query"

import { api } from "@/lib/api-client"
import type { ChangeRequest } from "@/lib/change-request"
import { POLL } from "@/lib/query-timing"
import { changeRequestKeys } from "@/lib/change-request"

export const approvalKeys = {
  all: changeRequestKeys.all,
  list: (pending: boolean) => ["change-requests", pending] as const,
}

export const approvalsQueryOptions = (pending: boolean) =>
  queryOptions({
    queryKey: approvalKeys.list(pending),
    queryFn: ({ signal }) => api.get<ChangeRequest[]>(`/change-requests?pending=${pending}`, { signal }),
    refetchInterval: pending ? POLL.slow : false,
  })

const one = (id: string) => `/change-requests/${encodeURIComponent(id)}`
export const approveRequest = (id: string) => api.post<ChangeRequest>(`${one(id)}/approve`)
export const rejectRequest = ({ id, note }: { id: string; note: string }) =>
  api.post<ChangeRequest>(`${one(id)}/reject`, { note })
export const withdrawRequest = (id: string) => api.post<ChangeRequest>(`${one(id)}/withdraw`)
