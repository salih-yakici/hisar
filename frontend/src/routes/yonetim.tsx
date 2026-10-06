import { Outlet, createFileRoute, notFound, redirect } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"

import { OPS_NAV_GROUPS } from "@/app/navigation"
import { AppShell } from "@/app/app-shell"
import { opsMeQueryOptions } from "@/features/ops/api"
import { OpsUserMenu } from "@/features/ops/components/ops-user-menu"
import { ApiError } from "@/lib/api-error"
import { isOpsHost } from "@/lib/ops-host"

/** Operatör konsolu (ADR-029): yalnızca ops ana makinesinde; oturum yoksa konsol giriş sayfası. */
export const Route = createFileRoute("/yonetim")({
  beforeLoad: async ({ context }) => {
    if (!isOpsHost()) throw notFound()
    try {
      await context.queryClient.ensureQueryData(opsMeQueryOptions)
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) throw redirect({ to: "/yonetim/giris" })
      throw error
    }
  },
  component: OpsLayout,
})

function OpsLayout() {
  const { t } = useTranslation()
  return (
    <AppShell
      groups={OPS_NAV_GROUPS}
      homeTo="/yonetim/basvurular"
      tenantName={t("Operatör konsolu")}
      footer={t("Müşteri içeriği burada görünmez")}
      headerEnd={<OpsUserMenu />}
    >
      <Outlet />
    </AppShell>
  )
}
