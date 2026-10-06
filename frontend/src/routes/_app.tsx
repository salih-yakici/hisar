import { Outlet, createFileRoute, redirect } from "@tanstack/react-router"

import { AppShell } from "@/app/app-shell"
import { UserMenu } from "@/features/auth/components/user-menu"
import { useMe } from "@/features/auth/hooks/use-me"
import { requireSession } from "@/features/auth/guard"
import { CurrencyProvider } from "@/lib/currency"

/** Panel: oturum + etkin kiracı şart; değilse /baslangic (docs/10 › Kayıt ve başvuru). */
export const Route = createFileRoute("/_app")({
  beforeLoad: async ({ context, location }) => {
    const entry = await requireSession(context.queryClient, location.href)
    if (entry.kind !== "app") throw redirect({ to: "/baslangic" })
  },
  component: AppLayout,
})

function AppLayout() {
  const me = useMe()
  return (
    <AppShell
      headerEnd={<UserMenu />}
      tenantName={me.tenant?.name}
      canManage={me.role === "owner" || me.role === "admin"}
    >
      <CurrencyProvider currency={me.currency}>
        <Outlet />
      </CurrencyProvider>
    </AppShell>
  )
}
