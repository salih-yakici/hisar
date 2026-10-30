import { useSuspenseQuery } from "@tanstack/react-query"

import { meQueryOptions } from "../api"
import { resolveEntry } from "../entry"

const PENDING_POLL_MS = 30_000

/** Rota beforeLoad'da önceden yüklenir; bileşen beklemeden okur. */
export function useMe() {
  return useSuspenseQuery(meQueryOptions).data
}

/** /onboarding: başvuru beklerken durum 30 sn'de bir yoklanır; onay gelince ekran kendiliğinden değişir. */
export function useMeWhileWaiting() {
  return useSuspenseQuery({
    ...meQueryOptions,
    refetchInterval: (query) =>
      query.state.data && resolveEntry(query.state.data).kind === "pending" ? PENDING_POLL_MS : false,
    refetchIntervalInBackground: false,
  }).data
}
