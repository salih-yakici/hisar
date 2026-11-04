import { useCallback, useMemo } from "react"
import { Outlet, createFileRoute, redirect, useNavigate } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"

import { AppShell } from "@/app/app-shell"
import { NotificationBell, type BellItem } from "@/components/shared/notification-bell"
import { useApprovals } from "@/features/approvals/hooks"
import { UserMenu } from "@/features/auth/components/user-menu"
import { useMe } from "@/features/auth/hooks/use-me"
import { requireSession } from "@/features/auth/guard"
import type { TaskApproval } from "@/features/tasks/api"
import { useTaskApprovals } from "@/features/tasks/hooks"
import { useBrowserNotifications } from "@/lib/browser-notifications"
import type { ChangeRequest } from "@/lib/change-request"
import { toolText } from "@/lib/tool-labels"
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
  const requests = useMemo(() => approvals.data?.filter((r) => !r.mine), [approvals.data])
  const taskApprovals = useTaskApprovals() // GK: onayımı bekleyen görev işlemleri
  useAccountLinkResult() // ADR-072: bağlı sistemden dönüşte sonuç bildirimi
  useToolLabels() // araçların okunur adları, katalogdan (adım, onay kartı)
  return (
    <AppShell
      headerEnd={
        <>
          <Notifications tasks={taskApprovals.data} requests={canManage ? requests : NONE} />
          <UserMenu />
        </>
      }
      tenantName={me.tenant?.name}
      canManage={canManage}
      badges={{ "/approvals": requests?.length ?? 0, "/tasks": taskApprovals.data?.length ?? 0 }}
    >
      <CurrencyProvider currency={me.currency}>
        <Outlet />
      </CurrencyProvider>
    </AppShell>
  )
}

const NONE: ChangeRequest[] = []
const TASK = "task:"
const REQUEST = "cr:"

/** Zil ve tarayıcı bildirimi: kenar çubuğu sayaçlarının aynı verisi (görev onayları, başkalarının istekleri). */
function Notifications({ tasks, requests }: { tasks?: TaskApproval[]; requests?: ChangeRequest[] }) {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const items = useMemo<BellItem[] | undefined>(() => {
    if (tasks === undefined || requests === undefined) return undefined
    const action = (a: TaskApproval) => toolText(a.tool, a.arguments, "act") ?? a.tool
    return [
      ...tasks.map((a) => ({
        id: TASK + a.action_id,
        kind: t("Görevin onayını bekliyor"),
        title: a.task_name,
        detail: `${a.connection} · ${action(a)}`,
        since: a.since,
      })),
      ...requests.map((r) => ({
        id: REQUEST + r.id,
        kind: t("Onayını bekleyen istek"),
        title: r.target_label,
        detail: t("{{who}} istedi", { who: r.requester_email ?? r.requested_by }),
        since: r.created_at,
      })),
    ].sort((a, b) => b.since.localeCompare(a.since))
  }, [tasks, requests, t])
  const open = useCallback(
    (id: string) => {
      const task = id.startsWith(TASK) ? tasks?.find((a) => TASK + a.action_id === id) : undefined
      if (task) void navigate({ to: "/tasks/$taskId", params: { taskId: task.task_id }, search: { run: task.run_id } })
      else void navigate({ to: "/approvals" })
    },
    [tasks, navigate]
  )
  // Masaüstü bildiriminde içerik yok: yalnızca ne beklediği ve görevin / isteğin adı
  const notices = useMemo(() => items?.map((x) => ({ id: x.id, title: x.kind, body: x.title })), [items])
  const browser = useBrowserNotifications(notices, open)
  return (
    <NotificationBell
      items={items ?? []}
      onOpen={open}
      permission={browser.permission}
      onEnableBrowser={() => void browser.request()}
    />
  )
}
