import { useState } from "react"
import { LockIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { StatusBadge } from "@/components/shared/status-badge"
import { Button } from "@/components/ui/button"
import { SYSTEM_ROLE_LABELS } from "@/lib/permission-labels"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { useAssignmentCounts, useRoles } from "../hooks/use-access"
import { canManageRoles, roleDeleteBlock, roleEditBlock } from "../rules"
import type { TenantRole } from "../types"
import { DeleteRoleDialog } from "./delete-role-dialog"
import { RoleAssignmentsSheet } from "./role-assignments-sheet"
import { AccessChangeNote, RoleName } from "./role-name"
import { RoleSheet } from "./role-sheet"
import { lookup } from "@/lib/lookup"

type Counts = Record<string, { users: number; groups: number } | undefined>

/**
 * Ayarlar › Roller (YT2): sistem rolleri kilitli, kurum rolleri düzenlenir. `platform.roles.view` salt okur görür;
 * `platform.roles.manage` oluşturur, düzenler, siler. Yetki sunucuda (K4); burada yalnızca gösterim.
 */
export function RolesPanel({ actorPerms, actorEmail }: { actorPerms: readonly string[]; actorEmail: string }) {
  const { t } = useTranslation()
  const roles = useRoles()
  const manage = canManageRoles(actorPerms)
  const custom = (roles.data ?? []).filter((r) => !r.system)
  const counts = useAssignmentCounts(custom.map((r) => r.key))
  const [editing, setEditing] = useState<{ role?: TenantRole } | null>(null)
  const [assigning, setAssigning] = useState<TenantRole | null>(null)
  const [deleting, setDeleting] = useState<TenantRole | null>(null)
  const createButton = manage ? <Button onClick={() => setEditing({})}>{t("Rol oluştur")}</Button> : undefined

  let content
  if (roles.isPending) content = <LoadingSkeleton rows={4} />
  else if (roles.isError) content = <ErrorState error={roles.error} onRetry={() => roles.refetch()} />
  else {
    const actions = {
      onOpen: (r: TenantRole) => setEditing({ role: r }),
      onAssign: setAssigning,
      onDelete: setDeleting,
    }
    content = (
      <div className="flex flex-col gap-3">
        <RolesTable roles={roles.data} counts={counts} actorPerms={actorPerms} {...actions} />
        {custom.length === 0 && (
          <EmptyState
            description={
              manage
                ? t(
                    "Sistem rolleri herkese uymuyorsa kendi rolünü tanımla: örneğin yalnızca koleksiyonları yöneten bir “Bilgi editörü”."
                  )
                : t("Kurumun henüz kendi rolü yok. Rol tanımlamak için kurum sahibinden yetki iste.")
            }
            action={createButton}
          />
        )}
      </div>
    )
  }

  return (
    <section className="flex flex-col gap-4" aria-labelledby="roles-title">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div className="flex max-w-3xl flex-col gap-1">
          <h2 id="roles-title" className="text-lg font-semibold">
            {t("Roller")}
          </h2>
          <p className="text-sm text-muted-foreground">
            {t(
              "Rol bir izin kümesidir. Sistem rolleri (Sahip, Yönetici, Üye) değişmez; farklı bir ihtiyaç için kendi rolünü oluştur ve kişilere ya da gruplara ver."
            )}
          </p>
          {!manage && <p className="text-sm text-muted-foreground">{t("Rolleri yalnızca görüntüleyebilirsin.")}</p>}
        </div>
        {custom.length > 0 && createButton}
      </div>
      <AccessChangeNote />
      {content}
      <RoleSheet
        open={!!editing}
        onOpenChange={(o) => !o && setEditing(null)}
        role={editing?.role}
        actorPerms={actorPerms}
      />
      <RoleAssignmentsSheet
        role={assigning}
        onOpenChange={(o) => !o && setAssigning(null)}
        actorPerms={actorPerms}
        actorEmail={actorEmail}
      />
      {manage && <DeleteRoleDialog role={deleting} onOpenChange={(o) => !o && setDeleting(null)} />}
    </section>
  )
}

type TableProps = {
  roles: TenantRole[]
  counts: Counts
  actorPerms: readonly string[]
  onOpen: (r: TenantRole) => void
  onAssign: (r: TenantRole) => void
  onDelete: (r: TenantRole) => void
}

function RolesTable(props: TableProps) {
  const { t } = useTranslation()
  const { roles, counts } = props
  return (
    <>
      <ul className="flex flex-col divide-y rounded-lg border bg-card md:hidden" aria-label={t("Roller")}>
        {roles.map((r) => (
          <li key={r.key} className="flex flex-col gap-2 p-4">
            <RoleTitle role={r} />
            {r.description && <p className="text-label text-muted-foreground">{r.description}</p>}
            <p className="text-label text-muted-foreground tabular-nums">
              {t("{{count}} izin", { count: r.permissions.length })} · <AssignmentText role={r} counts={counts} />
            </p>
            <div className="-ml-2.5 flex flex-wrap gap-1">
              <RowActions role={r} {...props} />
            </div>
          </li>
        ))}
      </ul>
      <div className="hidden rounded-lg border bg-card md:block">
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>{t("Rol")}</TableHead>
              <TableHead>{t("Açıklama")}</TableHead>
              <TableHead className="text-right">{t("İzin")}</TableHead>
              <TableHead>{t("Atama")}</TableHead>
              <TableHead>
                <span className="sr-only">{t("İşlemler")}</span>
              </TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {roles.map((r) => (
              <TableRow key={r.key}>
                <TableCell>
                  <RoleTitle role={r} />
                </TableCell>
                <TableCell className="max-w-80 whitespace-normal text-muted-foreground">
                  <span className="line-clamp-2">{r.description || "—"}</span>
                </TableCell>
                <TableCell className="text-right tabular-nums">{r.permissions.length}</TableCell>
                <TableCell className="text-muted-foreground tabular-nums">
                  <AssignmentText role={r} counts={counts} />
                </TableCell>
                <TableCell className="text-right whitespace-nowrap">
                  <RowActions role={r} {...props} />
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </div>
    </>
  )
}

function RoleTitle({ role }: { role: TenantRole }) {
  const { t } = useTranslation()
  return (
    <span className="flex min-w-0 flex-wrap items-center gap-2">
      <span className="font-medium">
        <RoleName role={role} />
      </span>
      {role.system ? (
        <StatusBadge tone="neutral">
          <LockIcon aria-hidden className="mr-1 size-3" />
          {t("Sistem rolü")}
        </StatusBadge>
      ) : (
        <span className="font-mono text-xs text-muted-foreground" translate="no">
          {role.key}
        </span>
      )}
    </span>
  )
}

function AssignmentText({ role, counts }: { role: TenantRole; counts: Counts }) {
  const { t } = useTranslation()
  if (role.system) return <>{t("Kullanıcılar ekranından")}</>
  const c = counts[role.key]
  if (!c) return <span aria-label={t("Yükleniyor…")}>…</span>
  return <>{t("{{users}} kişi, {{groups}} grup", c)}</>
}

function RowActions({ role, actorPerms, onOpen, onAssign, onDelete }: TableProps & { role: TenantRole }) {
  const { t } = useTranslation()
  const name = role.system ? t(lookup(SYSTEM_ROLE_LABELS, role.key) ?? role.key) : role.display_name
  const editable = !roleEditBlock(actorPerms, role)
  const deletable = !roleDeleteBlock(actorPerms, role)
  return (
    <>
      <Button variant="ghost" size="sm" onClick={() => onOpen(role)}>
        <span aria-hidden="true">{editable ? t("Düzenle") : t("İzinler")}</span>
        <span className="sr-only">
          {editable ? t("“{{name}}” rolünü düzenle", { name }) : t("“{{name}}” rolünün izinlerini gör", { name })}
        </span>
      </Button>
      {!role.system && (
        <Button variant="ghost" size="sm" onClick={() => onAssign(role)}>
          <span aria-hidden="true">{t("Atamalar")}</span>
          <span className="sr-only">{t("“{{name}}” rolünün atamaları", { name })}</span>
        </Button>
      )}
      {deletable && (
        <Button
          variant="ghost"
          size="sm"
          className="text-destructive hover:text-destructive"
          onClick={() => onDelete(role)}
        >
          <span aria-hidden="true">{t("Sil")}</span>
          <span className="sr-only">{t("“{{name}}” rolünü sil", { name })}</span>
        </Button>
      )}
    </>
  )
}
