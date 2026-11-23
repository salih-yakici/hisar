/**
 * Operatör kokpiti: platformun tek bakışta durumu — seni bekleyen onaylar, son 30 günün özeti, canlı kapasite,
 * kurumlar ve hızlı bağlantılar. Veri mevcut uçlardan (yalnızca sayılar, müşteri içeriği yok, ADR-029).
 */
import type { ReactNode } from "react"
import { Link } from "@tanstack/react-router"
import { ActivityIcon, AlertTriangleIcon, Building2Icon, CoinsIcon, ExternalLinkIcon, GaugeIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { StatusBadge } from "@/components/shared/status-badge"
import { useFormatSpend } from "@/lib/currency-provider"
import { formatCompact, formatDateTime, formatPercent } from "@/lib/format"
import {
  useApplications,
  useAssistantHealthOverview,
  useMcpPending,
  useOpsTools,
  useSsoQueue,
  useTenants,
} from "../hooks"
import { statusOf } from "../status"
import type { OpsTenant } from "../types"
import { CapacityPanel } from "./capacity-panel"
import { capacityTone } from "@/lib/health-thresholds"

const CAPACITY_BAR = { good: "bg-primary", warn: "bg-warning", bad: "bg-destructive" } as const

export function Cockpit() {
  return (
    <div className="flex flex-col gap-6">
      <Waiting />
      <Summary />
      <div className="grid gap-6 lg:grid-cols-[minmax(0,2fr)_minmax(0,1fr)] lg:items-start">
        <TenantsTable />
        <div className="flex flex-col gap-6">
          <CapacityPanel />
          <QuickLinks />
        </div>
      </div>
    </div>
  )
}

/** Seni bekleyenler: onay kuyrukları; sıfırsa sakin. */
function Waiting() {
  const { t } = useTranslation()
  const applications = useApplications()
  const mcp = useMcpPending()
  const sso = useSsoQueue()
  const items: [string, number | undefined, "/ops/applications" | "/ops/mcp" | "/ops/sso"][] = [
    [t("Kurum başvurusu"), applications.data?.length, "/ops/applications"],
    [t("MCP onayı"), mcp.data?.length, "/ops/mcp"],
    [t("SSO onayı"), sso.data?.filter((r) => r.status === "submitted").length, "/ops/sso"],
  ]
  return (
    <section aria-label={t("Seni bekleyenler")} className="grid gap-3 sm:grid-cols-3">
      {items.map(([label, count, to]) => (
        <Link
          key={to}
          to={to}
          className="flex items-center justify-between gap-3 rounded-xl border bg-card px-4 py-3 shadow-xs transition-shadow hover:shadow-md focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"
        >
          <span className="text-sm text-muted-foreground">{label}</span>
          {count === undefined ? (
            <span className="text-sm text-muted-foreground">…</span>
          ) : count > 0 ? (
            <StatusBadge tone="warning">{t("{{count}} bekliyor", { count })}</StatusBadge>
          ) : (
            <StatusBadge tone="success">{t("Bekleyen yok")}</StatusBadge>
          )}
        </Link>
      ))}
    </section>
  )
}

function Tile({
  icon: Icon,
  label,
  value,
  hint,
  to,
  wide = false,
}: {
  icon: typeof GaugeIcon
  label: string
  value: string
  hint?: ReactNode
  to?: "/ops/assistant-health"
  /** Dar ekranda iki sütun (beşinci kart tek kalmasın) */
  wide?: boolean
}) {
  const body = (
    <>
      <span className="flex items-center gap-2 text-label text-muted-foreground">
        <Icon aria-hidden className="size-4" />
        {label}
      </span>
      <span className="text-2xl font-semibold tabular-nums">{value}</span>
      {hint && <span className="text-xs text-muted-foreground">{hint}</span>}
    </>
  )
  const cls = `flex flex-col gap-1 rounded-xl border bg-card p-4 shadow-xs${wide ? " col-span-2 lg:col-span-1" : ""}`
  return to ? (
    <Link to={to} className={`${cls} transition-shadow hover:shadow-md`}>
      {body}
    </Link>
  ) : (
    <div className={cls}>{body}</div>
  )
}

/** Son 30 gün: kurumların toplamı (liste fiyatı değil, kurumun ödediği), hata oranı, sorunlu asistan. */
function Summary() {
  const { t } = useTranslation()
  const tenants = useTenants()
  const health = useAssistantHealthOverview(7)
  const formatSpend = useFormatSpend()
  if (tenants.isPending) return <LoadingSkeleton rows={2} />
  if (tenants.isError) return <ErrorState error={tenants.error} onRetry={() => void tenants.refetch()} />
  const all = tenants.data
  const active = all.filter((x) => x.status === "active")
  const tokens = all.reduce((n, x) => n + x.usage.tokens, 0)
  const requests = all.reduce((n, x) => n + x.usage.requests, 0)
  const failed = all.reduce((n, x) => n + x.usage.failed, 0)
  const spend = all.reduce((n, x) => n + x.customer_spend, 0)
  const flagged = health.data?.rows.filter((r) => r.flags.length > 0).length
  return (
    <section aria-label={t("Son 30 gün")} className="grid grid-cols-2 gap-3 lg:grid-cols-5">
      <Tile
        icon={Building2Icon}
        label={t("Etkin kurum")}
        value={String(active.length)}
        hint={t("{{count}} kurum toplam", { count: all.length })}
      />
      <Tile
        icon={GaugeIcon}
        label={t("Token, son 30 gün")}
        value={formatCompact(tokens)}
        hint={t("{{count}} istek", { count: requests })}
      />
      <Tile
        icon={CoinsIcon}
        label={t("Harcama, son 30 gün")}
        value={formatSpend(spend)}
        hint={t("Kurumların ödediği fiyatla")}
      />
      <Tile
        icon={ActivityIcon}
        label={t("Hata oranı")}
        value={requests ? formatPercent(failed / requests) : "—"}
        hint={t("{{count}} başarısız istek", { count: failed })}
      />
      <Tile
        icon={AlertTriangleIcon}
        label={t("Sorunlu asistan, 7 gün")}
        value={flagged === undefined ? "…" : String(flagged)}
        hint={t("Eşik aşanlar: hata, yavaşlık, bulamama")}
        to="/ops/assistant-health"
        wide
      />
    </section>
  )
}

function TenantsTable() {
  const { t } = useTranslation()
  const tenants = useTenants()
  const health = useAssistantHealthOverview(7)
  const formatSpend = useFormatSpend()
  if (tenants.isPending) return <LoadingSkeleton rows={4} />
  if (tenants.isError) return <ErrorState error={tenants.error} onRetry={() => void tenants.refetch()} />
  const flagged = new Map<string, number>()
  for (const r of health.data?.rows ?? [])
    if (r.flags.length) flagged.set(r.tenant_slug, (flagged.get(r.tenant_slug) ?? 0) + 1)
  const rows = [...tenants.data].sort((a, b) => b.usage.tokens - a.usage.tokens)
  return (
    <section
      aria-labelledby="cockpit-tenants"
      className="flex min-w-0 flex-col gap-3 rounded-xl border bg-card p-5 shadow-xs"
    >
      <div className="flex items-baseline justify-between gap-2">
        <h2 id="cockpit-tenants" className="text-base font-semibold">
          {t("Kurumlar")}
        </h2>
        <Link to="/ops/tenants" className="text-label text-primary underline-offset-4 hover:underline">
          {t("Tümü")}
        </Link>
      </div>
      {rows.length === 0 ? (
        <p className="text-sm text-muted-foreground">{t("Henüz kurum yok. Başvurular onaylanınca burada görünür.")}</p>
      ) : (
        <ul className="flex flex-col divide-y">
          {rows.map((x) => (
            <TenantRow key={x.slug} tenant={x} flagged={flagged.get(x.slug) ?? 0} formatSpend={formatSpend} />
          ))}
        </ul>
      )}
    </section>
  )
}

function TenantRow({
  tenant: x,
  flagged,
  formatSpend,
}: {
  tenant: OpsTenant
  flagged: number
  formatSpend: (v: number) => string
}) {
  const { t } = useTranslation()
  const status = statusOf(x.status)
  const share = x.monthly_budget ? Math.min(x.customer_spend / x.monthly_budget, 1) : null
  return (
    <li className="flex flex-wrap items-center gap-x-6 gap-y-2 py-3">
      <div className="flex min-w-0 flex-1 basis-56 flex-col gap-0.5">
        <span className="flex flex-wrap items-center gap-2">
          <Link
            to="/ops/tenants/$slug"
            params={{ slug: x.slug }}
            className="font-medium underline-offset-4 hover:underline"
          >
            {x.name}
          </Link>
          <StatusBadge tone={status.tone}>{t(status.label)}</StatusBadge>
          {flagged > 0 && <StatusBadge tone="danger">{t("{{count}} sorunlu asistan", { count: flagged })}</StatusBadge>}
        </span>
        <span className="text-xs text-muted-foreground">
          {t("{{users}} kullanıcı · son etkinlik {{when}}", {
            users: x.users,
            when: x.last_activity ? formatDateTime(x.last_activity) : t("yok"),
          })}
        </span>
      </div>
      <div className="flex w-40 flex-col gap-1 text-xs text-muted-foreground tabular-nums">
        <span>{t("{{tokens}} token", { tokens: formatCompact(x.usage.tokens) })}</span>
        {share === null ? (
          <span>{t("{{spend}} · bütçe sınırsız", { spend: formatSpend(x.customer_spend) })}</span>
        ) : (
          <>
            <span>
              {formatSpend(x.customer_spend)} / {formatSpend(x.monthly_budget ?? 0)}
            </span>
            <span className="h-1.5 overflow-hidden rounded-full bg-muted" aria-hidden>
              <span
                className={`block h-full ${CAPACITY_BAR[capacityTone(share)]}`}
                style={{ width: `${share * 100}%` }}
              />
            </span>
          </>
        )}
      </div>
    </li>
  )
}

function QuickLinks() {
  const { t } = useTranslation()
  const tools = useOpsTools()
  if (!tools.data?.length) return null
  return (
    <section aria-labelledby="cockpit-tools" className="flex flex-col gap-2 rounded-xl border bg-card p-5 shadow-xs">
      <h2 id="cockpit-tools" className="text-base font-semibold">
        {t("Hızlı bağlantılar")}
      </h2>
      <ul className="flex flex-col gap-1">
        {tools.data.map((x) => (
          <li key={x.key}>
            <a
              href={x.url}
              target="_blank"
              rel="noreferrer"
              className="flex items-center justify-between gap-2 rounded-md px-2 py-1.5 text-sm hover:bg-muted"
            >
              <span className="flex flex-col">
                <span className="font-medium">{x.name}</span>
                <span className="text-xs text-muted-foreground">{x.description}</span>
              </span>
              <ExternalLinkIcon aria-hidden className="size-4 shrink-0 text-muted-foreground" />
            </a>
          </li>
        ))}
      </ul>
    </section>
  )
}
