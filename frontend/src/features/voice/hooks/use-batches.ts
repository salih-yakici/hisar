import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import {
  addBatchFile,
  batchQueryOptions,
  batchesQueryOptions,
  cancelBatch,
  createBatch,
  deleteBatch,
  startBatch,
  transcriptQueryOptions,
  voiceKeys,
} from "../api"
import type { Batch, BatchStatus } from "../types"
import { POLL } from "@/lib/query-timing"

const ACTIVE: BatchStatus[] = ["waiting_window", "queued", "running"]
const active = (status: string) => ACTIVE.includes(status as BatchStatus)

/** İşlenen iş varken liste 5 sn'de bir yenilenir (ekran kilitlenmez; başka sayfaya geçilebilir). */
export const useBatches = () =>
  useQuery({
    ...batchesQueryOptions,
    refetchInterval: (query) =>
      (query.state.data as Batch[] | undefined)?.some((b) => active(b.status)) ? POLL.running : false,
  })

export const useBatch = (id: string) =>
  useQuery({
    ...batchQueryOptions(id),
    refetchInterval: (query) => (query.state.data && active(query.state.data.status) ? POLL.running : false),
  })

export const useTranscript = (batch: string, item: string, enabled: boolean) =>
  useQuery({ ...transcriptQueryOptions(batch, item), enabled })

function useBatchMutation<TVars, TData>(fn: (vars: TVars) => Promise<TData>) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: fn,
    onSettled: () => void queryClient.invalidateQueries({ queryKey: voiceKeys.batches }),
  })
}

export const useCreateBatch = () => useBatchMutation(createBatch)
export const useAddBatchFile = () => useBatchMutation(addBatchFile)
export const useStartBatch = () => useBatchMutation(startBatch)
export const useCancelBatch = () => useBatchMutation(cancelBatch)
export const useDeleteBatch = () => useBatchMutation(deleteBatch)
