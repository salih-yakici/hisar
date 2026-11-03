import { Outlet, createFileRoute, redirect } from "@tanstack/react-router"

import { AppShell } from "@/app/app-shell"
import { useApprovals } from "@/features/approvals/hooks"
import { UserMenu } from "@/features/auth/components/user-menu"
import { useMe } from "@/features/auth/hooks/use-me"
import { requireSession } from "@/features/auth/guard"
import { useTaskApprovals } from "@/features/tasks/hooks"
import { useAccountLinkResult } from "@/lib/account-link/hooks"
import { CurrencyProvider } from "@/lib/currency"
import { useToolLabels } from "@/lib/chat/hooks"

/** Panel: oturum + etkin kiracı şart; değilse /onboarding (docs/10 › Kayıt ve başvuru). */
export const Route = createFileRoute("/_app")({
  beforeLoad: async ({ context, location }) => {
    const entry = await requireSession(context.queryClient, location.href)
    if (entry.kind !== "app") throw redirect({ to: "/onboarding" })
  },
  component: AppLayout,
})

function AppLayout() {
  const me = useMe()
  const canManage = me.role === "owner" || me.role === "admin"
  // Dört göz (ADR-052): başkalarının onayımı bekleyen istekleri
  const approvals = useApprovals(true, canManage)
  const waiting = (approvals.data ?? []).filter((r) => !r.mine).length
  const taskApprovals = useTaskApprovals() // GK: onayımı bekleyen görev işlemleri
  useAccountLinkResult() // ADR-072: bağlı sistemden dönüşte sonuç bildirimi
  useToolLabels() // araçların okunur adları, katalogdan (adım, onay kartı)
  return (
    <AppShell
      headerEnd={<UserMenu />}
      tenantName={me.tenant?.name}
      canManage={canManage}
      badges={{ "/approvals": waiting, "/tasks": taskApprovals.data?.length ?? 0 }}
    >
      <CurrencyProvider currency={me.currency}>
        <Outlet />
      </CurrencyProvider>
    </AppShell>
  )
}
