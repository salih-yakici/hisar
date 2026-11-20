import { useId, useState } from "react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { SidePanel } from "@/components/shared/side-panel"
import { StatusBadge } from "@/components/shared/status-badge"
import { Button } from "@/components/ui/button"
import { DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Label } from "@/components/ui/label"
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select"
import { errorMessage } from "@/lib/errors"
import {
  useAccessUsers,
  useGrantRole,
  useGroups,
  useRevokeRole,
  useRoleAssignments,
  useRoles,
  useSetGroupRoles,
} from "../hooks/use-access"
import { canGrantToUsers, canManageGroups, grantBlock, groupPermissions, missingPermissions, sameEmail } from "../rules"
import type { TenantRole } from "../types"
import { AccessChangeNote, RoleName } from "./role-name"

/** Rolü kişiye / gruba verme ve geri alma (YT2 §2.2). Engeller önceden gerekçesiyle; karar sunucunun (K4). */
export function RoleAssignmentsSheet({
  role,
  onOpenChange,
  actorPerms,
  actorEmail,
}: {
  role: TenantRole | null
  onOpenChange: (open: boolean) => void
  actorPerms: readonly string[]
  actorEmail: string
}) {
  return (
    <SidePanel open={!!role} onOpenChange={onOpenChange}>
      {role && <Assignments role={role} actorPerms={actorPerms} actorEmail={actorEmail} />}
    </SidePanel>
  )
}

function Assignments({
  role,
  actorPerms,
  actorEmail,
}: {
  role: TenantRole
  actorPerms: readonly string[]
  actorEmail: string
}) {
  const { t } = useTranslation()
  const assignments = useRoleAssignments(role.key)
  const userBlock = !canGrantToUsers(actorPerms)
    ? t("Kişiye rol vermek için kullanıcıları yönetme yetkin olmalı.")
    : grantBlock(actorPerms, role) && t(grantBlock(actorPerms, role)!)
  const groupBlock = !canManageGroups(actorPerms)
    ? t("Gruba rol vermek için grupları yönetme yetkin olmalı.")
    : grantBlock(actorPerms, role) && t(grantBlock(actorPerms, role)!)

  return (
    <div className="flex flex-col gap-6">
      <DialogHeader>
        <DialogTitle>
          {t("Atamalar")}: <RoleName role={role} />
        </DialogTitle>
        <DialogDescription>
          {t("Rol doğrudan kişiye ya da gruba verilir; gruptaki herkes rolün izinlerini alır.")}
        </DialogDescription>
      </DialogHeader>
      {assignments.isPending ? (
        <LoadingSkeleton rows={4} />
      ) : assignments.isError ? (
        <ErrorState error={assignments.error} onRetry={() => assignments.refetch()} />
      ) : (
        <>
          <UsersSection
            role={role}
            holders={assignments.data.users}
            block={userBlock || null}
            actorEmail={actorEmail}
          />
          <GroupsSection
            role={role}
            holders={assignments.data.groups}
            block={groupBlock || null}
            actorPerms={actorPerms}
          />
        </>
      )}
      <AccessChangeNote />
    </div>
  )
}

function UsersSection({
  role,
  holders,
  block,
  actorEmail,
}: {
  role: TenantRole
  holders: { id: string; email: string }[]
  block: string | null
  actorEmail: string
}) {
  const { t } = useTranslation()
  const selectId = useId()
  const users = useAccessUsers(!block)
  const grant = useGrantRole()
  const revoke = useRevokeRole()
  const [pick, setPick] = useState("")
  const held = new Set(holders.map((u) => u.id))
  const candidates = (users.data ?? []).filter((u) => !held.has(u.id) && !sameEmail(u.email, actorEmail))
  const error = grant.error ?? revoke.error

  const add = () => {
    const user = candidates.find((u) => u.id === pick)
    if (!user) return
    revoke.reset()
    grant.mutate(
      { key: role.key, userId: user.id },
      { onSuccess: () => (setPick(""), toast.success(t("Rol {{email}} kişisine verildi.", { email: user.email }))) }
    )
  }

  return (
    <section aria-labelledby={`${selectId}-h`} className="flex flex-col gap-3">
      <h3 id={`${selectId}-h`} className="text-sm font-semibold">
        {t("Kişiler")} <span className="font-normal text-muted-foreground tabular-nums">({holders.length})</span>
      </h3>
      {holders.length === 0 ? (
        <p className="text-sm text-muted-foreground">{t("Bu rol doğrudan hiçbir kişiye verilmemiş.")}</p>
      ) : (
        <ul className="flex flex-col divide-y rounded-lg border">
          {holders.map((u) => {
            const self = sameEmail(u.email, actorEmail)
            return (
              <li key={u.id} className="flex min-h-11 items-center justify-between gap-2 px-3 py-1.5">
                <span className="flex min-w-0 items-center gap-2">
                  <span className="truncate text-sm">{u.email}</span>
                  {self && <StatusBadge tone="neutral">{t("Sen")}</StatusBadge>}
                </span>
                {!block && !self && (
                  <Button
                    variant="ghost"
                    size="sm"
                    disabled={revoke.isPending}
                    onClick={() => (grant.reset(), revoke.mutate({ key: role.key, userId: u.id }))}
                  >
                    <span aria-hidden="true">{t("Geri al")}</span>
                    <span className="sr-only">{t("Rolü {{email}} kişisinden geri al", { email: u.email })}</span>
                  </Button>
                )}
              </li>
            )
          })}
        </ul>
      )}
      {block ? (
        <p className="text-xs text-muted-foreground">{block}</p>
      ) : (
        <div className="flex flex-col gap-1.5">
          <Label htmlFor={selectId}>{t("Kişiye ver")}</Label>
          <div className="flex gap-2">
            <NativeSelect
              id={selectId}
              className="min-w-0 flex-1"
              value={pick}
              onChange={(e) => setPick(e.target.value)}
              disabled={users.isPending || candidates.length === 0}
            >
              <NativeSelectOption value="">
                {users.isPending
                  ? t("Kişiler yükleniyor…")
                  : candidates.length
                    ? t("Kişi seç")
                    : t("Verilebilecek kişi yok")}
              </NativeSelectOption>
              {candidates.map((u) => (
                <NativeSelectOption key={u.id} value={u.id}>
                  {u.email}
                </NativeSelectOption>
              ))}
            </NativeSelect>
            <Button type="button" onClick={add} disabled={!pick || grant.isPending}>
              {grant.isPending ? t("Veriliyor…") : t("Ver")}
            </Button>
          </div>
          <p className="text-xs text-muted-foreground">{t("Kendi rolünü değiştiremezsin; listede sen yoksun.")}</p>
        </div>
      )}
      {error && (
        <p role="alert" className="text-sm text-destructive">
          {errorMessage(error)}
        </p>
      )}
    </section>
  )
}

function GroupsSection({
  role,
  holders,
  block,
  actorPerms,
}: {
  role: TenantRole
  holders: string[]
  block: string | null
  actorPerms: readonly string[]
}) {
  const { t } = useTranslation()
  const selectId = useId()
  const groups = useGroups()
  const roles = useRoles()
  const setRoles = useSetGroupRoles()
  const [pick, setPick] = useState("")
  const all = groups.data ?? []
  const byName = new Map(all.map((g) => [g.name, g]))
  // K4: grubun var olan rollerinin izinleri de kişide olmalı (yeni ve eski izinler)
  const blocked = (name: string) => {
    const g = byName.get(name)
    return !!g && missingPermissions(actorPerms, groupPermissions(g, roles.data ?? [])).length > 0
  }
  const candidates = all.filter((g) => !holders.includes(g.name))

  const change = (name: string, on: boolean) => {
    const g = byName.get(name)
    if (!g) return
    const next = on ? [...g.roles, role.key] : g.roles.filter((r) => r !== role.key)
    setRoles.mutate(
      { name, roles: next },
      {
        onSuccess: () => {
          if (on) setPick("")
          toast.success(
            on ? t("Rol “{{name}}” grubuna verildi.", { name }) : t("Rol “{{name}}” grubundan alındı.", { name })
          )
        },
      }
    )
  }

  return (
    <section aria-labelledby={`${selectId}-h`} className="flex flex-col gap-3">
      <h3 id={`${selectId}-h`} className="text-sm font-semibold">
        {t("Gruplar")} <span className="font-normal text-muted-foreground tabular-nums">({holders.length})</span>
      </h3>
      {holders.length === 0 ? (
        <p className="text-sm text-muted-foreground">{t("Bu rol hiçbir gruba verilmemiş.")}</p>
      ) : (
        <ul className="flex flex-col divide-y rounded-lg border">
          {holders.map((name) => (
            <li key={name} className="flex min-h-11 items-center justify-between gap-2 px-3 py-1.5">
              <span className="truncate font-mono text-sm" translate="no">
                {name}
              </span>
              {!block && !blocked(name) && (
                <Button variant="ghost" size="sm" disabled={setRoles.isPending} onClick={() => change(name, false)}>
                  <span aria-hidden="true">{t("Geri al")}</span>
                  <span className="sr-only">{t("Rolü “{{name}}” grubundan geri al", { name })}</span>
                </Button>
              )}
            </li>
          ))}
        </ul>
      )}
      {block ? (
        <p className="text-xs text-muted-foreground">{block}</p>
      ) : (
        <div className="flex flex-col gap-1.5">
          <Label htmlFor={selectId}>{t("Gruba ver")}</Label>
          <div className="flex gap-2">
            <NativeSelect
              id={selectId}
              className="min-w-0 flex-1"
              value={pick}
              onChange={(e) => setPick(e.target.value)}
              disabled={groups.isPending || candidates.length === 0}
            >
              <NativeSelectOption value="">
                {groups.isPending
                  ? t("Gruplar yükleniyor…")
                  : candidates.length
                    ? t("Grup seç")
                    : t("Verilebilecek grup yok")}
              </NativeSelectOption>
              {candidates.map((g) => (
                <NativeSelectOption key={g.name} value={g.name} disabled={blocked(g.name)}>
                  {blocked(g.name) ? t("{{name}} (taşımadığın izinler var)", { name: g.name }) : g.name}
                </NativeSelectOption>
              ))}
            </NativeSelect>
            <Button type="button" onClick={() => change(pick, true)} disabled={!pick || setRoles.isPending}>
              {setRoles.isPending ? t("Veriliyor…") : t("Ver")}
            </Button>
          </div>
        </div>
      )}
      {setRoles.isError && (
        <p role="alert" className="text-sm text-destructive">
          {errorMessage(setRoles.error)}
        </p>
      )}
    </section>
  )
}
