/** Koruma › Dene sekmesi: profiller, taban ve durum yüklenince Dene paneli. */
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { useGuardFloor, useGuardProfiles, useGuardStatus } from "../hooks/use-guard"
import { TryPanel } from "./try-panel"

export function TryTab() {
  const profiles = useGuardProfiles()
  const status = useGuardStatus()
  const floor = useGuardFloor()
  const queries = [profiles, status, floor]
  const failed = queries.find((q) => q.isError)
  if (failed) return <ErrorState error={failed.error} onRetry={() => queries.forEach((q) => void q.refetch())} />
  if (!profiles.data || !status.data || !floor.data) return <LoadingSkeleton rows={4} />
  const topics = [...(floor.data.rules.topics ?? []), ...profiles.data.flatMap((p) => p.policy.rules?.topics ?? [])]
  return <TryPanel profiles={profiles.data} status={status.data} topics={topics} />
}
