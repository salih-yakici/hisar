import { useCallback, useMemo } from "react"
import { Navigate, Outlet, useNavigate } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"
import { AppShell } from "@/app/app-shell"
import { NAV_GROUPS } from "@/app/navigation"
import { NotificationBell, type BellItem } from "@/components/shared/notification-bell"
import { useApprovals } from "@/features/approvals/hooks"
import { UserMenu } from "@/features/auth/components/user-menu"
import { useMe } from "@/features/auth/hooks/use-me"
import { sessionOwnerOf } from "@/features/auth/session-owner"
import type { Task, TaskApproval } from "@/features/tasks/api"
import { useTaskApprovals, useTasks } from "@/features/tasks/hooks"
import { useTenant } from "@/features/tenant/hooks/use-tenant"
import { useBrowserNotifications } from "@/lib/browser-notifications"
import type { ChangeRequest } from "@/lib/change-request"
import { toolText } from "@/lib/tool-labels"
import { useAccountLinkResult } from "@/lib/account-link/hooks"
import { CurrencyProvider } from "@/lib/currency-provider"
import { can } from "@/lib/permissions"
import { useToolLabels } from "@/lib/chat/hooks"
import { SessionOwnerProvider } from "@/lib/session-state"
import { useProjectsEnabled, useTenantLogoUrl } from "@/lib/tenant-limits/hooks"

/** Panel: oturum + etkin kiracı şart; değilse /onboarding (docs/10 › Kayıt ve başvuru). */

export function AppLayout() {
  const me = useMe()
  const canReview = can(me, "platform.approvals.review")
  // Dört göz (ADR-052): başkalarının onayımı bekleyen istekleri
  const approvals = useApprovals(true, canReview)
  const requests = useMemo(() => approvals.data?.filter((r) => !r.mine), [approvals.data])
  const taskApprovals = useTaskApprovals() // GK: onayımı bekleyen görev işlemleri
  const tasks = useTasks(60_000) // kendiliğinden duran görevim (zil)
  const paused = useMemo(() => tasks.data?.filter((x) => x.mine && x.auto_paused), [tasks.data])
  useAccountLinkResult() // ADR-072: bağlı sistemden dönüşte sonuç bildirimi
  useToolLabels() // araçların okunur adları, katalogdan (adım, onay kartı)
  // Projeler girişi kurumda açıkken; kurum yüklenmeden yok (açılıp kaybolmaz). Yaptırım sunucuda
  const groups = useProjectsEnabled() ? NAV_GROUPS : NAV_WITHOUT_PROJECTS
  const logoUrl = useTenantLogoUrl() // görseli sohbet izni olan okur (sunucu); izinsiz rolde Fabreon işareti
  // Durum yönlendirmeden sonra geldiyse (`setupPending` kısa bekler) kilit burada tamamlanır (IKK)
  if (useTenant().data?.setup_state === "pending") return <Navigate to="/setup" replace />
  return (
    <AppShell
      groups={groups}
      headerEnd={
        <>
          <Notifications tasks={taskApprovals.data} requests={canReview ? requests : NONE} paused={paused} />
          <UserMenu />
        </>
      }
      tenantName={me.tenant?.name}
      logoUrl={can(me, "conversations.chat.use") ? logoUrl : undefined}
      permissions={me.permissions ?? []}
      badges={{ "/approvals": requests?.length ?? 0, "/tasks": taskApprovals.data?.length ?? 0 }}
    >
      <CurrencyProvider currency={me.currency}>
        <SessionOwnerProvider owner={sessionOwnerOf(me)}>
          <Outlet />
        </SessionOwnerProvider>
      </CurrencyProvider>
    </AppShell>
  )
}
const NONE: ChangeRequest[] = []
const NAV_WITHOUT_PROJECTS = NAV_GROUPS.map((g) => ({ ...g, items: g.items.filter((i) => i.to !== "/projects") }))
const TASK = "task:"
const REQUEST = "cr:"
const PAUSED = "paused:"
/** Zil ve tarayıcı bildirimi: kenar çubuğu sayaçlarının aynı verisi (görev onayları, başkalarının istekleri). */
function Notifications({
  tasks,
  requests,
  paused,
}: {
  tasks?: TaskApproval[]
  requests?: ChangeRequest[]
  paused?: Task[]
}) {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const items = useMemo<BellItem[] | undefined>(() => {
    if (tasks === undefined || requests === undefined || paused === undefined) return undefined
    const action = (a: TaskApproval) => toolText(a.tool, a.arguments, "act") ?? a.tool
    return [
      ...tasks.map((a) => ({
        id: TASK + a.action_id,
        heading: t("Görevin onayını bekliyor"),
        title: a.task_name,
        detail: `${a.connection} · ${action(a)}`,
        since: a.since,
      })),
      ...paused.map((x) => ({
        // her durma ayrı bildirim: son koşu kimliğiyle (yeniden başlatılıp yine durursa yeni madde)
        id: `${PAUSED}${x.id}:${x.last_run_id ?? ""}`,
        heading: t("Görev durdu"),
        title: x.name,
        detail: x.paused_reason ?? "",
        since: x.last_run_at ?? x.created_at,
      })),
      ...requests.map((r) => ({
        id: REQUEST + r.id,
        heading: t("Onayını bekleyen istek"),
        title: r.target_label,
        detail: t("{{who}} istedi", { who: r.requester_email ?? r.requested_by }),
        since: r.created_at,
      })),
    ].sort((a, b) => b.since.localeCompare(a.since))
  }, [tasks, requests, paused, t])
  const open = useCallback(
    (id: string) => {
      const task = id.startsWith(TASK) ? tasks?.find((a) => TASK + a.action_id === id) : undefined
      const stopped = id.startsWith(PAUSED) ? paused?.find((x) => id.startsWith(`${PAUSED}${x.id}:`)) : undefined
      if (task) void navigate({ to: "/tasks/$taskId", params: { taskId: task.task_id }, search: { run: task.run_id } })
      else if (stopped) void navigate({ to: "/tasks/$taskId", params: { taskId: stopped.id } })
      else void navigate({ to: "/approvals" })
    },
    [tasks, paused, navigate]
  )
  // Masaüstü bildiriminde içerik yok: yalnızca ne beklediği ve görevin / isteğin adı
  const notices = useMemo(() => items?.map((x) => ({ id: x.id, title: x.heading, body: x.title })), [items])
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
