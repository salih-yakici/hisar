import { createFileRoute, redirect } from "@tanstack/react-router"
import { meQueryOptions } from "@/features/auth/api"
import { can } from "@/lib/permissions"
import { OverviewPage } from "./-overview/overview-page"

export const Route = createFileRoute("/_app/")({
  // Üyeler girişte Sohbet'e düşer (ADR-037); Panel yöneticinin özeti
  beforeLoad: async ({ context }) => {
    const me = await context.queryClient.ensureQueryData(meQueryOptions)
    if (!can(me, "analytics.view")) throw redirect({ to: "/chat", replace: true })
  },
  component: OverviewPage,
})
