import { createFileRoute } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"

import { PageHeader } from "@/components/shared/page-header"
import { TenantsPanel } from "@/features/ops/components/tenants-panel"
import type { TenantStatus } from "@/features/ops/types"

const STATUSES = ["active", "suspended", "pending_approval", "provisioning", "rejected"] as const

export const Route = createFileRoute("/ops/tenants/")({
  validateSearch: (s: Record<string, unknown>): { q?: string; status?: TenantStatus } => ({
    q: typeof s.q === "string" && s.q ? s.q.slice(0, 100) : undefined,
    status: STATUSES.includes(s.status as TenantStatus) ? (s.status as TenantStatus) : undefined,
  }),
  component: TenantsPage,
})

function TenantsPage() {
  const { t } = useTranslation()
  const { q, status } = Route.useSearch()
  const navigate = Route.useNavigate()
  return (
    <div className="flex flex-col gap-6">
      <PageHeader title={t("Kurumlar")} description={t("Tüm müşteriler: durum, hacim ve son 30 günün kullanımı.")} />
      <TenantsPanel
        q={q ?? ""}
        status={status ?? ""}
        onChange={(next) =>
          void navigate({
            search: (prev) => ({
              q: next.q !== undefined ? next.q || undefined : prev.q,
              status: next.status !== undefined ? next.status || undefined : prev.status,
            }),
            replace: true,
          })
        }
      />
    </div>
  )
}
