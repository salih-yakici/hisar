import { useState } from "react"
import { useTranslation } from "react-i18next"

import { StatusBadge } from "@/components/shared/status-badge"
import { Button } from "@/components/ui/button"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { canEditUser, canManageUsers, roleLabel } from "../roles"
import type { User } from "../types"
import { EditUserDialog } from "@/features/users/components/edit-user-dialog"
import { RemoveUserButton } from "@/features/users/components/remove-user-button"
import { UserDetailSheet } from "./user-detail-sheet"
import { hasPerm } from "@/lib/permissions"

/** Sunum. Kişi kendini çıkaramaz (kilitlenmeyi önler); rol/grup düzenleyebilir. `platform.roles.view` taşıyan kişi
 * ayrıntısında Erişim sekmesini görür (izin → kaynak, YT2). */
export function UsersTable({
  users,
  actorPerms,
  actorEmail,
}: {
  users: User[]
  actorPerms: readonly string[]
  actorEmail: string
}) {
  const { t } = useTranslation()
  const manage = canManageUsers(actorPerms)
  const canViewAccess = hasPerm(actorPerms, "platform.roles.view")
  const actions = manage || canViewAccess
  const [detail, setDetail] = useState<User | null>(null)
  const detailButton = (u: User) =>
    canViewAccess && (
      <Button variant="ghost" size="sm" onClick={() => setDetail(u)}>
        <span aria-hidden="true">{t("Erişim")}</span>
        <span className="sr-only">{t("{{email}} kişisinin erişimi", { email: u.email })}</span>
      </Button>
    )
  const rows = users.map((u) => {
    const self = u.email.toLowerCase() === actorEmail.toLowerCase()
    return { user: u, self, editable: canEditUser(actorPerms, u.role) }
  })
  return (
    <>
      <UsersList rows={rows} actorPerms={actorPerms} detailButton={detailButton} />
      <div className="hidden rounded-lg border bg-card md:block">
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>{t("E-posta")}</TableHead>
              <TableHead>{t("Rol")}</TableHead>
              <TableHead>{t("Gruplar")}</TableHead>
              {actions && (
                <TableHead>
                  <span className="sr-only">{t("İşlemler")}</span>
                </TableHead>
              )}
            </TableRow>
          </TableHeader>
          <TableBody>
            {rows.map(({ user: u, self, editable }) => {
              return (
                <TableRow key={u.id}>
                  <TableCell>
                    <span className="inline-flex items-center gap-2">
                      <span className="max-w-72 truncate">{u.email}</span>
                      {self && <StatusBadge tone="neutral">{t("Sen")}</StatusBadge>}
                    </span>
                  </TableCell>
                  <TableCell>{t(roleLabel(u.role))}</TableCell>
                  <TableCell>
                    {u.groups.length ? (
                      <span className="flex flex-wrap gap-1">
                        <Groups groups={u.groups} />
                      </span>
                    ) : (
                      <span className="text-muted-foreground">—</span>
                    )}
                  </TableCell>
                  {actions && (
                    <TableCell className="text-right whitespace-nowrap">
                      {detailButton(u)}
                      {editable && <EditUserDialog user={u} actorPerms={actorPerms} />}
                      {editable && !self && <RemoveUserButton user={u} />}
                    </TableCell>
                  )}
                </TableRow>
              )
            })}
          </TableBody>
        </Table>
      </div>
      <UserDetailSheet user={detail} onOpenChange={(o) => !o && setDetail(null)} canViewAccess={canViewAccess} />
    </>
  )
}

type Row = { user: User; self: boolean; editable: boolean }

/** Dar ekran (< md): tablo yerine kart listesi; işlemler yatay kaydırmanın arkasında kalmaz. */
function UsersList({
  rows,
  actorPerms,
  detailButton,
}: {
  rows: Row[]
  actorPerms: readonly string[]
  detailButton: (u: User) => React.ReactNode
}) {
  const { t } = useTranslation()
  return (
    <ul className="flex flex-col divide-y rounded-lg border bg-card md:hidden">
      {rows.map(({ user: u, self, editable }) => (
        <li key={u.id} className="flex flex-col gap-2 p-4">
          <div className="flex min-w-0 items-center gap-2">
            <span className="truncate">{u.email}</span>
            {self && <StatusBadge tone="neutral">{t("Sen")}</StatusBadge>}
          </div>
          <div className="flex flex-wrap items-center gap-1 text-label text-muted-foreground">
            <span className="mr-1">{t(roleLabel(u.role))}</span>
            <Groups groups={u.groups} />
          </div>
          <div className="-ml-2.5 flex gap-1 empty:hidden">
            {detailButton(u)}
            {editable && <EditUserDialog user={u} actorPerms={actorPerms} />}
            {editable && !self && <RemoveUserButton user={u} />}
          </div>
        </li>
      ))}
    </ul>
  )
}

function Groups({ groups }: { groups: string[] }) {
  return groups.map((g) => (
    <StatusBadge key={g} tone="neutral">
      <span className="font-mono" translate="no">
        {g}
      </span>
    </StatusBadge>
  ))
}
