import { useTranslation } from "react-i18next"

import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { StatusBadge } from "@/components/shared/status-badge"
import {
  SYSTEM_ROLE_LABELS,
  groupByModule,
  moduleLabel,
  moduleOf,
  parseRoleName,
  permissionLabel,
} from "@/lib/permission-labels"
import { useTenantRoles, useUserAccess } from "../hooks/use-users"
import type { PermissionSource, TenantRole } from "../types"
import { UserResources } from "./user-resources"
import { lookup } from "@/lib/lookup"

/**
 * Kişinin Erişim sekmesi (YT2 "neden yetkili"): her izin ve kaynağı — doğrudan rol, grup üzerinden ya da realm'in
 * varsayılan rolü; kapsanan izinde kapsayan. Modüle göre gruplu. Keycloak'tan, önbelleksiz (docs/03).
 */
export function UserAccess({ userId }: { userId: string }) {
  const { t } = useTranslation()
  const access = useUserAccess(userId)
  const roles = useTenantRoles(true)
  if (access.isPending) return <LoadingSkeleton rows={5} />
  if (access.isError) return <ErrorState error={access.error} onRetry={() => access.refetch()} />
  const { permissions, groups } = access.data
  const roleText = (name: string) => roleDisplay(name, roles.data ?? [], t)
  if (permissions.length === 0)
    return (
      <EmptyState
        description={t(
          "Bu kişinin hiçbir izni yok. Ona Kullanıcılar ekranından bir sistem rolü ya da Ayarlar › Roller'den kurum rolü ver."
        )}
      />
    )
  const directRoles = [...new Set(access.data.roles.filter((r) => !r.group && !r.default).map((r) => r.role))]
  return (
    <div className="flex flex-col gap-5">
      <dl className="grid gap-3 text-sm sm:grid-cols-2">
        <div className="flex flex-col gap-1">
          <dt className="text-xs text-muted-foreground">{t("Doğrudan roller")}</dt>
          <dd className="flex flex-wrap gap-1">
            {directRoles.length ? (
              directRoles.map((r) => (
                <StatusBadge key={r} tone="neutral">
                  {roleText(r)}
                </StatusBadge>
              ))
            ) : (
              <span className="text-muted-foreground">—</span>
            )}
          </dd>
        </div>
        <div className="flex flex-col gap-1">
          <dt className="text-xs text-muted-foreground">{t("Gruplar")}</dt>
          <dd className="flex flex-wrap gap-1">
            {groups.length ? (
              groups.map((g) => (
                <StatusBadge key={g} tone="neutral">
                  <span className="font-mono" translate="no">
                    {g}
                  </span>
                </StatusBadge>
              ))
            ) : (
              <span className="text-muted-foreground">—</span>
            )}
          </dd>
        </div>
      </dl>
      <p className="text-xs text-muted-foreground">
        {t("İzin değişikliği kişinin oturumuna en geç 5 dakikada yansır; burada Keycloak'taki güncel durum görünür.")}
      </p>
      <UserResources resources={access.data.resources ?? []} />
      {groupByModule(permissions, (p) => moduleOf(p.name)).map(([module, items]) => (
        <section key={module} aria-label={t(moduleLabel(module))} className="flex flex-col rounded-lg border">
          <h3 className="flex items-center justify-between gap-2 border-b bg-muted/40 px-3 py-2 text-sm font-medium">
            {t(moduleLabel(module))}
            <span className="text-xs font-normal text-muted-foreground tabular-nums">{items.length}</span>
          </h3>
          <ul className="flex flex-col divide-y">
            {items.map((p) => (
              <li
                key={p.name}
                className="flex flex-col gap-1.5 px-3 py-2 sm:flex-row sm:items-start sm:justify-between"
              >
                <span className="flex min-w-0 flex-col gap-0.5">
                  <span className="text-sm">{t(permissionLabel(p.name))}</span>
                  <span className="font-mono text-xs break-all text-muted-foreground" translate="no">
                    {p.name}
                  </span>
                </span>
                <ul className="flex flex-wrap gap-1 sm:max-w-[55%] sm:justify-end" aria-label={t("Kaynak")}>
                  {p.sources.map((s, i) => (
                    <li key={i}>
                      <StatusBadge tone="neutral">{sourceText(s, roleText, t)}</StatusBadge>
                    </li>
                  ))}
                </ul>
              </li>
            ))}
          </ul>
        </section>
      ))}
    </div>
  )
}

type T = (key: string, options?: Record<string, unknown>) => string

function roleDisplay(name: string, roles: TenantRole[], t: T): string {
  const parsed = parseRoleName(name)
  if (!parsed) return t("Doğrudan izin")
  if (parsed.system) return t(lookup(SYSTEM_ROLE_LABELS, parsed.key) ?? parsed.key)
  return roles.find((r) => r.key === parsed.key)?.display_name || parsed.key
}

/** Kaynak satırı: "Yönetici (doğrudan)", "Finans okur · finans grubu", "Üye (varsayılan)"; kapsananda kapsayan. */
function sourceText(s: PermissionSource, roleText: (name: string) => string, t: T): string {
  const role = roleText(s.role)
  const permissionRole = !parseRoleName(s.role)
  let text = s.group
    ? t("{{role}} · {{group}} grubu", { role, group: s.group })
    : s.default
      ? t("{{role}} (varsayılan)", { role })
      : permissionRole
        ? role
        : t("{{role}} (doğrudan)", { role })
  if (s.implied_by) text = t("{{source}} · {{perm}} kapsıyor", { source: text, perm: s.implied_by })
  return text
}
