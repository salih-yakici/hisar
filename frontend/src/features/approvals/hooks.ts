import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import { approvalsQueryOptions, approveRequest, rejectRequest, withdrawRequest } from "./api"

export const useApprovals = (pending: boolean, enabled = true) =>
  useQuery({ ...approvalsQueryOptions(pending), enabled })

function useDecision<TVars, TData>(fn: (vars: TVars) => Promise<TData>) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: fn,
    // onay işlemi uygular: asistan, skill, araç, kural ve yayın kuralı ekranları da tazelenir
    onSettled: () => queryClient.invalidateQueries(),
  })
}

export const useApprove = () => useDecision(approveRequest)
export const useReject = () => useDecision(rejectRequest)
export const useWithdraw = () => useDecision(withdrawRequest)
