import { useSuspenseQuery } from "@tanstack/react-query"

import { meQueryOptions } from "../api"
import { resolveEntry } from "../entry"
import { POLL } from "@/lib/query-timing"

/** Rota beforeLoad'da önceden yüklenir; bileşen beklemeden okur. */
export function useMe() {
  return useSuspenseQuery(meQueryOptions).data
}

/** /onboarding: başvuru beklerken durum 30 sn'de bir yoklanır; onay gelince ekran kendiliğinden değişir. */
export function useMeWhileWaiting() {
  return useSuspenseQuery({
    ...meQueryOptions,
    refetchInterval: (query) =>
      query.state.data && resolveEntry(query.state.data).kind === "pending" ? POLL.slow : false,
    refetchIntervalInBackground: false,
  }).data
}
