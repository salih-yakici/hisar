import { useTranslation } from "react-i18next"

import { AccessHistoryList } from "@/components/shared/access-history-list"
import { SidePanel } from "@/components/shared/side-panel"
import { StatusBadge } from "@/components/shared/status-badge"
import { DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { roleLabel } from "../roles"
import type { User } from "../types"
import { useTenantRoles } from "../hooks/use-users"
import { UserAccess } from "./user-access"

/** Kişi ayrıntısı: Özet (sistem rolü, gruplar), Erişim (izin → kaynak, YT2) ve Geçmiş (verilen / alınan yetkiler,
 * EG). Erişim ve Geçmiş `platform.roles.view` ister. */
export function UserDetailSheet({
  user,
  onOpenChange,
  canViewAccess,
}: {
  user: User | null
  onOpenChange: (open: boolean) => void
  canViewAccess: boolean
}) {
  const { t } = useTranslation()
  return (
    <SidePanel open={!!user} onOpenChange={onOpenChange} wide>
      {user && (
        <>
          <DialogHeader>
            <DialogTitle className="break-all">{user.email}</DialogTitle>
            <DialogDescription>
              {t("{{role}} · {{count}} izin", { role: t(roleLabel(user.role)), count: user.permissions.length })}
            </DialogDescription>
          </DialogHeader>
          <Tabs defaultValue={canViewAccess ? "access" : "summary"}>
            <TabsList>
              <TabsTrigger value="summary">{t("Özet")}</TabsTrigger>
              {canViewAccess && <TabsTrigger value="access">{t("Erişim")}</TabsTrigger>}
              {canViewAccess && <TabsTrigger value="history">{t("Geçmiş")}</TabsTrigger>}
            </TabsList>
            <TabsContent value="summary" className="pt-2">
              <dl className="grid gap-4 text-sm">
                <div className="flex flex-col gap-1">
                  <dt className="text-xs text-muted-foreground">{t("Sistem rolü")}</dt>
                  <dd>{t(roleLabel(user.role))}</dd>
                </div>
                <div className="flex flex-col gap-1">
                  <dt className="text-xs text-muted-foreground">{t("Gruplar")}</dt>
                  <dd className="flex flex-wrap gap-1">
                    {user.groups.length ? (
                      user.groups.map((g) => (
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
            </TabsContent>
            {canViewAccess && (
              <TabsContent value="access" className="pt-2">
                <UserAccess userId={user.id} />
              </TabsContent>
            )}
            {canViewAccess && (
              <TabsContent value="history" className="pt-2">
                <UserHistory userId={user.id} />
              </TabsContent>
            )}
          </Tabs>
        </>
      )}
    </SidePanel>
  )
}

/** Kişinin erişim geçmişi (EG): rol / grup olayları ve etkin izin farkları, yeniden eskiye. */
function UserHistory({ userId }: { userId: string }) {
  const { t } = useTranslation()
  const roles = useTenantRoles(true)
  return (
    <AccessHistoryList
      filters={{ user: userId }}
      roleName={(key) => roles.data?.find((r) => r.key === key)?.display_name}
      emptyText={t("Bu kişinin erişiminde henüz kayıtlı bir değişiklik yok.")}
    />
  )
}
