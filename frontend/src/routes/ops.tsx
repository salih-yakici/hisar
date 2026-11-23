import { Outlet, createFileRoute, notFound, redirect } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"

import { OPS_NAV_GROUPS } from "@/app/navigation"
import { AppShell } from "@/app/app-shell"
import { opsMeQueryOptions } from "@/features/ops/api"
import { OpsUserMenu } from "@/features/ops/components/ops-user-menu"
import { OpsBadges } from "@/features/ops/components/ops-badges"
import { useIsPlatformOperator, useOpsMe } from "@/features/ops/hooks"
import { ApiError } from "@/lib/api-error"
import { CurrencyProvider } from "@/lib/currency-provider"
import { isOpsHost } from "@/lib/ops-host"

/** Operatör konsolu (ADR-029): yalnızca ops ana makinesinde; oturum yoksa konsol giriş sayfası. */
export const Route = createFileRoute("/ops")({
  beforeLoad: async ({ context }) => {
    if (!isOpsHost()) throw notFound()
    try {
      await context.queryClient.ensureQueryData(opsMeQueryOptions)
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) throw redirect({ to: "/ops/login" })
      throw error
    }
  },
  component: OpsLayout,
})

function OpsLayout() {
  const { t } = useTranslation()
  const me = useOpsMe()
  const operator = useIsPlatformOperator()
  // Katalog editörü yalnızca Şablonlar'ı görür (SK); yetki backend'de (operator_role_required)
  const groups = operator
    ? OPS_NAV_GROUPS
    : OPS_NAV_GROUPS.map((g) => ({ ...g, items: g.items.filter((i) => i.catalogEditor) }))
  return (
    <OpsBadges enabled={operator}>
      {(badges) => (
        <AppShell
          groups={groups}
          badges={badges}
          homeTo={operator ? "/ops/overview" : "/ops/templates"}
          tenantName={t("Operatör konsolu")}
          footer={t("Müşteri içeriği burada görünmez")}
          headerEnd={<OpsUserMenu />}
        >
          <CurrencyProvider currency={me.data?.currency}>
            <Outlet />
          </CurrencyProvider>
        </AppShell>
      )}
    </OpsBadges>
  )
}
