import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { useTenant } from "../hooks/use-tenant"
import { TenantSummary } from "./tenant-summary"

export function TenantPanel() {
  const tenant = useTenant()
  if (tenant.isPending) return <LoadingSkeleton rows={4} />
  if (tenant.isError) return <ErrorState error={tenant.error} onRetry={() => tenant.refetch()} />
  return <TenantSummary tenant={tenant.data} />
}
