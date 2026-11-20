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
  useAddMember,
  useGroupMembers,
  useRemoveMember,
  useRoles,
  useSetGroupRoles,
} from "../hooks/use-access"
import {
  canManageGroups,
  canViewGroupSso,
  canViewRoles,
  groupPermissions,
  missingPermissions,
  sameEmail,
} from "../rules"
import type { TenantGroup, TenantRole, User } from "../types"
import { GroupSsoSection } from "./group-sso"
import { AccessChangeNote, RoleName } from "./role-name"

/** Grup ayrıntısı: üyeler (ekle / çıkar), gruba verilen kurum rolleri (tek kaydetmeyle), SSO eşlemesi. */
export function GroupSheet({
  group,
  onOpenChange,
  actorPerms,
  actorEmail,
}: {
  group: TenantGroup | null
  onOpenChange: (open: boolean) => void
  actorPerms: readonly string[]
  actorEmail: string
}) {
  const { t } = useTranslation()
  return (
    <SidePanel open={!!group} onOpenChange={onOpenChange}>
      {group && (
        <div className="flex flex-col gap-6">
          <DialogHeader>
            <DialogTitle className="font-mono" translate="no">
              {group.name}
            </DialogTitle>
            <DialogDescription>{t("Gruptaki herkes gruba verilen rollerin izinlerini alır.")}</DialogDescription>
          </DialogHeader>
          <GroupBody key={group.name} group={group} actorPerms={actorPerms} actorEmail={actorEmail} />
          <AccessChangeNote />
        </div>
      )}
    </SidePanel>
  )
}

function GroupBody({
  group,
  actorPerms,
  actorEmail,
}: {
  group: TenantGroup
  actorPerms: readonly string[]
  actorEmail: string
}) {
  const canView = canViewRoles(actorPerms)
  const members = useGroupMembers(group.name)
  const roles = useRoles(canView)
  if (members.isPending) return <LoadingSkeleton rows={4} />
  if (members.isError) return <ErrorState error={members.error} onRetry={() => members.refetch()} />
  const selfMember = members.data.some((u) => sameEmail(u.email, actorEmail))
  const missing = missingPermissions(actorPerms, groupPermissions(group, roles.data ?? []))
  const manage = canManageGroups(actorPerms)
  return (
    <>
      <Members group={group} members={members.data} manage={manage} missing={missing} actorEmail={actorEmail} />
      {canView && (
        <GroupRoles
          group={group}
          roles={roles.data}
          rolesError={roles.error}
          manage={manage}
          selfMember={selfMember}
          actorPerms={actorPerms}
        />
      )}
      {canViewGroupSso(actorPerms) && <GroupSsoSection group={group} actorPerms={actorPerms} missing={missing} />}
    </>
  )
}

function Members({
  group,
  members,
  manage,
  missing,
  actorEmail,
}: {
  group: TenantGroup
  members: User[]
  manage: boolean
  missing: string[]
  actorEmail: string
}) {
  const { t } = useTranslation()
  const selectId = useId()
  const block = !manage
    ? t("Üye eklemek ya da çıkarmak için grupları yönetme yetkin olmalı.")
    : missing.length
      ? t("Bu grubun rollerinde senin taşımadığın izinler var; üye ekleyemez ya da çıkaramazsın.")
      : null
  const users = useAccessUsers(!block)
  const add = useAddMember()
  const remove = useRemoveMember()
  const [pick, setPick] = useState("")
  const ids = new Set(members.map((u) => u.id))
  const candidates = (users.data ?? []).filter((u) => !ids.has(u.id) && !sameEmail(u.email, actorEmail))
  const error = add.error ?? remove.error

  const onAdd = () => {
    const user = candidates.find((u) => u.id === pick)
    if (!user) return
    remove.reset()
    add.mutate(
      { name: group.name, userId: user.id },
      { onSuccess: () => (setPick(""), toast.success(t("{{email}} gruba eklendi.", { email: user.email }))) }
    )
  }

  return (
    <section aria-labelledby={`${selectId}-h`} className="flex flex-col gap-3">
      <h3 id={`${selectId}-h`} className="text-sm font-semibold">
        {t("Üyeler")} <span className="font-normal text-muted-foreground tabular-nums">({members.length})</span>
      </h3>
      {members.length === 0 ? (
        <p className="text-sm text-muted-foreground">
          {block ? t("Grupta henüz kimse yok.") : t("Grupta henüz kimse yok. Aşağıdan ilk üyeyi ekle.")}
        </p>
      ) : (
        <ul className="flex flex-col divide-y rounded-lg border">
          {members.map((u) => {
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
                    disabled={remove.isPending}
                    onClick={() => (add.reset(), remove.mutate({ name: group.name, userId: u.id }))}
                  >
                    <span aria-hidden="true">{t("Çıkar")}</span>
                    <span className="sr-only">{t("{{email}} kişisini gruptan çıkar", { email: u.email })}</span>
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
          <Label htmlFor={selectId}>{t("Üye ekle")}</Label>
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
                    : t("Eklenebilecek kişi yok")}
              </NativeSelectOption>
              {candidates.map((u) => (
                <NativeSelectOption key={u.id} value={u.id}>
                  {u.email}
                </NativeSelectOption>
              ))}
            </NativeSelect>
            <Button type="button" onClick={onAdd} disabled={!pick || add.isPending}>
              {add.isPending ? t("Ekleniyor…") : t("Ekle")}
            </Button>
          </div>
          <p className="text-xs text-muted-foreground">{t("Kendi grup üyeliğini değiştiremezsin.")}</p>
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

function GroupRoles({
  group,
  roles,
  rolesError,
  manage,
  selfMember,
  actorPerms,
}: {
  group: TenantGroup
  roles: TenantRole[] | undefined
  rolesError: unknown
  manage: boolean
  selfMember: boolean
  actorPerms: readonly string[]
}) {
  const { t } = useTranslation()
  const id = useId()
  const save = useSetGroupRoles()
  const [chosen, setChosen] = useState<string[]>(group.roles)
  if (rolesError) return <ErrorState error={rolesError} />
  if (!roles) return <LoadingSkeleton rows={2} />
  const custom = roles.filter((r) => !r.system)
  const block = !manage
    ? t("Gruba rol vermek için grupları yönetme yetkin olmalı.")
    : selfMember
      ? t("Üyesi olduğun grubun rollerini değiştiremezsin; başka bir yöneticiden iste.")
      : null
  const dirty = [...chosen].sort().join() !== [...group.roles].sort().join()

  const onSave = () =>
    save.mutate(
      { name: group.name, roles: chosen },
      { onSuccess: () => toast.success(t("“{{name}}” grubunun rolleri kaydedildi.", { name: group.name })) }
    )

  return (
    <section aria-labelledby={`${id}-h`} className="flex flex-col gap-3">
      <h3 id={`${id}-h`} className="text-sm font-semibold">
        {t("Roller")}
      </h3>
      {custom.length === 0 ? (
        <p className="text-sm text-muted-foreground">
          {t("Kurumun kendi rolü yok. Önce Roller bölümünden bir rol oluştur; sistem rolleri gruba verilmez.")}
        </p>
      ) : (
        <ul className="flex flex-col divide-y rounded-lg border">
          {custom.map((r) => {
            const lacking = missingPermissions(actorPerms, r.permissions).length > 0
            const disabled = !!block || lacking
            const reason = `${id}-${r.key}-reason`
            return (
              <li key={r.key}>
                <label
                  htmlFor={`${id}-${r.key}`}
                  className="flex min-h-11 cursor-pointer items-start gap-3 px-3 py-2 has-[:disabled]:cursor-not-allowed"
                >
                  <input
                    id={`${id}-${r.key}`}
                    type="checkbox"
                    className="mt-0.5 size-4 shrink-0 accent-[var(--primary)]"
                    checked={chosen.includes(r.key)}
                    disabled={disabled}
                    aria-describedby={!block && lacking ? reason : undefined}
                    onChange={(e) =>
                      setChosen((c) => (e.target.checked ? [...c, r.key] : c.filter((x) => x !== r.key)))
                    }
                  />
                  <span className="flex min-w-0 flex-col gap-0.5">
                    <span className="text-sm">
                      <RoleName role={r} />
                    </span>
                    <span className="text-xs text-muted-foreground tabular-nums">
                      {t("{{count}} izin", { count: r.permissions.length })}
                    </span>
                    {!block && lacking && (
                      <span id={reason} className="text-xs text-muted-foreground">
                        {t("Bu rolde senin taşımadığın izinler var; veremez ya da alamazsın.")}
                      </span>
                    )}
                  </span>
                </label>
              </li>
            )
          })}
        </ul>
      )}
      {block && <p className="text-xs text-muted-foreground">{block}</p>}
      {save.isError && (
        <p role="alert" className="text-sm text-destructive">
          {errorMessage(save.error)}
        </p>
      )}
      {!block && custom.length > 0 && (
        <div className="flex justify-end">
          <Button type="button" onClick={onSave} disabled={!dirty || save.isPending}>
            {save.isPending ? t("Kaydediliyor…") : t("Rolleri kaydet")}
          </Button>
        </div>
      )}
    </section>
  )
}
