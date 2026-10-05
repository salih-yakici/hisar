import { useState } from "react"
import { useTranslation } from "react-i18next"

import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { Button } from "@/components/ui/button"
import { useUsers } from "../hooks/use-users"
import { canManageUsers } from "../roles"
import type { Role } from "../types"
import { InviteUserDialog } from "./invite-user-dialog"
import { UsersTable } from "./users-table"

/** Veri bağlayan bileşen; davet diyaloğu listeden bağımsız durur (bkz. api-keys-panel). */
export function UsersPanel({ actorRole, actorEmail }: { actorRole: Role | null; actorEmail: string }) {
  const users = useUsers()
  const { t } = useTranslation()
  const [inviteOpen, setInviteOpen] = useState(false)
  const manage = canManageUsers(actorRole)
  const inviteButton = manage ? <Button onClick={() => setInviteOpen(true)}>{t("Kişi davet et")}</Button> : undefined

  let content
  if (users.isPending) content = <LoadingSkeleton rows={3} />
  else if (users.isError) content = <ErrorState error={users.error} onRetry={() => users.refetch()} />
  else if (users.data.length === 0)
    content = <EmptyState description={t("Ekibini davet et; her kişi kendi hesabıyla girer.")} action={inviteButton} />
  else
    content = (
      <div className="flex flex-col gap-3">
        {inviteButton && <div className="flex justify-end">{inviteButton}</div>}
        <UsersTable users={users.data} actorRole={actorRole} actorEmail={actorEmail} />
      </div>
    )

  return (
    <>
      {content}
      {manage && <InviteUserDialog open={inviteOpen} onOpenChange={setInviteOpen} actorRole={actorRole} />}
    </>
  )
}
