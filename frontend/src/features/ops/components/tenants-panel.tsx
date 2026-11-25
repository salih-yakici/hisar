import { useMemo } from "react"
import { Link } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"

import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { StatusBadge } from "@/components/shared/status-badge"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { NativeSelect } from "@/components/ui/native-select"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { formatCompact, formatDateTime } from "@/lib/format"
import { useTenants } from "../hooks"
import { STATUS, statusOf } from "../status"
import type { OpsTenant, TenantStatus } from "../types"
import { useFormatSpend } from "@/lib/currency-provider"
import { tenantStatusValues } from "@/lib/ops-api-types.gen"
import { oneOf } from "@/lib/lookup"

/** Durum süzgeci: "Tümü" ve üretilen kümenin bütün durumları, `STATUS` satırındaki `rank` sırasıyla. */
export const FILTERS: (TenantStatus | "")[] = [
  "",
  ...[...tenantStatusValues].sort((a, b) => STATUS[a].rank - STATUS[b].rank),
]

/** Tüm kurumlar: durum, sayılar, son 30 gün kullanım. Arama ve süzgeç URL'de (bağlantı paylaşılabilir). */
export function TenantsPanel({
  q,
  status,
  onChange,
}: {
  q: string
  status: TenantStatus | ""
  onChange: (next: { q?: string; status?: TenantStatus | "" }) => void
}) {
  const { t } = useTranslation()
  const tenants = useTenants(status || undefined)
  const rows = useMemo(() => {
    const needle = q.trim().toLocaleLowerCase()
    return (tenants.data ?? []).filter(
      (r) => !needle || `${r.name} ${r.slug} ${r.requester_domain ?? ""}`.toLocaleLowerCase().includes(needle)
    )
  }, [tenants.data, q])

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end">
        <div className="flex min-w-0 flex-1 flex-col gap-1.5">
          <Label htmlFor="ops-search">{t("Ara")}</Label>
          <Input
            id="ops-search"
            type="search"
            value={q}
            onChange={(e) => onChange({ q: e.target.value })}
            placeholder={t("Kurum adı, kısa ad ya da alan adı")}
            autoComplete="off"
          />
        </div>
        <div className="flex flex-col gap-1.5 sm:w-56">
          <Label htmlFor="ops-status">{t("Durum")}</Label>
          <NativeSelect
            id="ops-status"
            value={status}
            onChange={(e) => {
              const next = e.target.value
              onChange({ status: oneOf(tenantStatusValues, next) ? next : "" })
            }}
          >
            {FILTERS.map((f) => (
              <option key={f || "all"} value={f}>
                {f ? t(STATUS[f].label) : t("Tümü")}
              </option>
            ))}
          </NativeSelect>
        </div>
      </div>
      {tenants.isPending ? (
        <LoadingSkeleton rows={5} />
      ) : tenants.isError ? (
        <ErrorState error={tenants.error} onRetry={() => tenants.refetch()} />
      ) : rows.length === 0 ? (
        <EmptyState
          description={
            q || status
              ? t("Bu aramaya uyan kurum yok. Süzgeci temizleyip tekrar bak.")
              : t("Henüz kurum yok. Başvurular onaylandıkça burada listelenir.")
          }
        />
      ) : (
        <>
          <p className="text-sm text-muted-foreground" aria-live="polite">
            {t("{{count}} kurum", { count: rows.length })}
          </p>
          <TenantCards rows={rows} />
          <TenantTable rows={rows} />
        </>
      )}
    </div>
  )
}

function TenantName({ row }: { row: OpsTenant }) {
  return (
    <Link
      to="/ops/tenants/$slug"
      params={{ slug: row.slug }}
      className="flex min-w-0 flex-col rounded-sm outline-none hover:underline focus-visible:ring-3 focus-visible:ring-ring/50"
    >
      <span className="truncate font-medium">{row.name}</span>
      <span className="truncate font-mono text-xs text-muted-foreground" translate="no">
        {row.slug}
      </span>
    </Link>
  )
}

function TenantTable({ rows }: { rows: OpsTenant[] }) {
  const { t } = useTranslation()
  const formatSpend = useFormatSpend()
  return (
    <div className="hidden rounded-lg border bg-card md:block">
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>{t("Kurum")}</TableHead>
            <TableHead>{t("Durum")}</TableHead>
            <TableHead className="text-right">{t("Kullanıcı")}</TableHead>
            <TableHead className="text-right">{t("Doküman")}</TableHead>
            <TableHead className="text-right">{t("Asistan")}</TableHead>
            <TableHead className="text-right">{t("İstek (30 gün)")}</TableHead>
            <TableHead className="text-right">{t("Fiyat")}</TableHead>
            <TableHead className="text-right">{t("Harcama (30 gün)")}</TableHead>
            <TableHead>{t("Son etkinlik")}</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {rows.map((r) => {
            const s = statusOf(r.status)
            return (
              <TableRow key={r.tenant_id}>
                <TableCell className="max-w-64">
                  <TenantName row={r} />
                </TableCell>
                <TableCell>
                  <StatusBadge tone={s.tone}>{t(s.label)}</StatusBadge>
                </TableCell>
                <TableCell className="text-right tabular-nums">{r.users}</TableCell>
                <TableCell className="text-right tabular-nums">{r.documents}</TableCell>
                <TableCell className="text-right tabular-nums">{r.assistants}</TableCell>
                <TableCell className="text-right tabular-nums">{formatCompact(r.usage.requests)}</TableCell>
                <TableCell className="text-right tabular-nums">
                  {r.price_factor === 1
                    ? t("Liste")
                    : r.price_factor < 1
                      ? t("%{{n}} indirim", { n: Math.round((1 - r.price_factor) * 1000) / 10 })
                      : t("Liste +%{{n}}", { n: Math.round((r.price_factor - 1) * 1000) / 10 })}
                </TableCell>
                <TableCell className="text-right tabular-nums">{formatSpend(r.customer_spend)}</TableCell>
                <TableCell className="text-muted-foreground">
                  {r.last_activity ? formatDateTime(r.last_activity) : "—"}
                </TableCell>
              </TableRow>
            )
          })}
        </TableBody>
      </Table>
    </div>
  )
}

function TenantCards({ rows }: { rows: OpsTenant[] }) {
  const { t } = useTranslation()
  return (
    <ul className="flex flex-col gap-3 md:hidden">
      {rows.map((r) => {
        const s = statusOf(r.status)
        return (
          <li key={r.tenant_id} className="flex flex-col gap-3 rounded-lg border bg-card p-4">
            <div className="flex items-start justify-between gap-3">
              <TenantName row={r} />
              <StatusBadge tone={s.tone}>{t(s.label)}</StatusBadge>
            </div>
            <p className="text-sm text-muted-foreground">
              {t("{{users}} kullanıcı · {{documents}} doküman · {{requests}} istek (30 gün)", {
                users: r.users,
                documents: r.documents,
                requests: formatCompact(r.usage.requests),
              })}
            </p>
          </li>
        )
      })}
    </ul>
  )
}
