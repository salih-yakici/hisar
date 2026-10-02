import { Outlet, createFileRoute, redirect } from "@tanstack/react-router"

import { AppShell } from "@/app/app-shell"
import { UserMenu } from "@/features/auth/components/user-menu"
import { requireSession } from "@/features/auth/guard"

/** Panel: oturum + etkin kiracı şart; değilse /baslangic (docs/10 › Kayıt ve başvuru). */
export const Route = createFileRoute("/_app")({
  beforeLoad: async ({ context, location }) => {
    const entry = await requireSession(context.queryClient, location.href)
    if (entry.kind !== "app") throw redirect({ to: "/baslangic" })
  },
  component: () => (
    <AppShell headerEnd={<UserMenu />}>
      <Outlet />
    </AppShell>
  ),
})
