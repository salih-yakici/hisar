import { createFileRoute, redirect } from "@tanstack/react-router"

import { meQueryOptions } from "@/features/auth/api"
import { requireSession } from "@/features/auth/guard"
import { needsReminder, readTenant } from "./-setup/access"
import { SetupPage } from "./-setup/setup-page"

/** Kurumun ilk kurulumu (IKK): bitmemişse herkes, hatırlatma gören kurumda yalnız kurulumu yapabilen yönetici. */
export const Route = createFileRoute("/setup")({
  beforeLoad: async ({ context, location }) => {
    const entry = await requireSession(context.queryClient, location.href)
    if (entry.kind !== "app") throw redirect({ to: "/onboarding" })
    const [me, tenant] = await Promise.all([
      context.queryClient.ensureQueryData(meQueryOptions),
      readTenant(context.queryClient),
    ])
    if (tenant?.setup_state !== "pending" && !needsReminder(me, tenant)) throw redirect({ to: "/" })
  },
  component: SetupPage,
})
