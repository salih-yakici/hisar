import { useState } from "react"
import { CornerDownRightIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { StatusBadge } from "@/components/shared/status-badge"
import { Button } from "@/components/ui/button"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { canAddSubgroup } from "@/lib/groups"
import { useGroupLimits } from "@/lib/tenant-limits/hooks"
import { useGroups, useRoles } from "../hooks/use-access"
import { canManageGroups, canViewRoles } from "../rules"
import type { TenantGroup, TenantRole } from "../types"
import { CreateGroupDialog, DeleteGroupDialog } from "./group-dialogs"
import { GroupSheet } from "./group-sheet"
import { AccessChangeNote, RoleName } from "./role-name"

/**
 * Ayarlar › Gruplar (YT2 K1, YT3 K4): kurum realm'inin grup ağacı. Grup adı yoldur (`departman/finans/muhasebe`);
 * alt grup üst grubun altında açılır, yeniden adlandırma / taşıma yok. Liste `platform.users.view`, değişiklik
 * `platform.groups.manage`. Üst gruba verilen rol ve kaynak erişimi alt gruplara iner. Ağacın derinliği kurumun
 * `group_depth_max` kısıtı: en alt düzeydeki gruba alt grup açılmaz (sunucu da uygular, `group_too_deep`).
 */
export function GroupsPanel({ actorPerms, actorEmail }: { actorPerms: readonly string[]; actorEmail: string }) {
  const { t } = useTranslation()
  const groups = useGroups()
  const roles = useRoles(canViewRoles(actorPerms))
  const manage = canManageGroups(actorPerms)
  const { groupDepthMax } = useGroupLimits()
  // Açık oluşturma penceresi: null kapalı, "" kök grup, yol o grubun altında
  const [createParent, setCreateParent] = useState<string | null>(null)
  // Ad tutulur, grup güncel listeden okunur: rol kaydı sonrası çekmece tazelenmiş grubu görür
  const [openName, setOpenName] = useState<string | null>(null)
  const [deleting, setDeleting] = useState<TenantGroup | null>(null)
  const open = groups.data?.find((g) => g.name === openName) ?? null
  const createButton = manage ? <Button onClick={() => setCreateParent("")}>{t("Grup aç")}</Button> : undefined

  let content
  if (groups.isPending) content = <LoadingSkeleton rows={4} />
  else if (groups.isError) content = <ErrorState error={groups.error} onRetry={() => groups.refetch()} />
  else if (groups.data.length === 0)
    content = (
      <EmptyState
        description={
          manage
            ? t(
                "İlk grubunu aç: ekipleri gruplayıp rolü bir kerede ver, asistan ve koleksiyon erişimini grupla aç. Departmanları alt grupla kur (departman/finans)."
              )
            : t("Kurumda henüz grup yok. Grup açmak için yöneticinden yetki iste.")
        }
        action={createButton}
      />
    )
  else
    content = (
      <GroupsTable
        groups={groups.data}
        roles={roles.data ?? []}
        manage={manage}
        depthMax={groupDepthMax}
        onOpen={(g) => setOpenName(g.name)}
        onDelete={setDeleting}
        onAddChild={(g) => setCreateParent(g.name)}
      />
    )

  return (
    <section className="flex flex-col gap-4" aria-labelledby="groups-title">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div className="flex max-w-3xl flex-col gap-1">
          <h2 id="groups-title" className="text-lg font-semibold">
            {t("Gruplar")}
          </h2>
          <p className="text-sm text-muted-foreground">
            {t(
              "Gruba verilen roller gruptaki herkese geçer. Gruplar iç içedir: üst gruba verilen rol ve asistan / koleksiyon erişimi alt gruplarına da iner."
            )}
          </p>
          {manage && (
            <p className="text-sm text-muted-foreground">
              {t("Grup ağacı en çok {{n}} düzey olabilir; en alt düzeydeki gruba alt grup açılmaz.", {
                n: groupDepthMax,
              })}
            </p>
          )}
          {!manage && <p className="text-sm text-muted-foreground">{t("Grupları yalnızca görüntüleyebilirsin.")}</p>}
        </div>
        {groups.data && groups.data.length > 0 && createButton}
      </div>
      <AccessChangeNote />
      {content}
      {manage && (
        <CreateGroupDialog
          open={createParent !== null}
          parent={createParent || null}
          onOpenChange={(o) => !o && setCreateParent(null)}
        />
      )}
      <GroupSheet
        group={open}
        onOpenChange={(o) => !o && setOpenName(null)}
        actorPerms={actorPerms}
        actorEmail={actorEmail}
      />
      {manage && <DeleteGroupDialog group={deleting} onOpenChange={(o) => !o && setDeleting(null)} />}
    </section>
  )
}

function GroupsTable({
  groups,
  roles,
  manage,
  depthMax,
  onOpen,
  onDelete,
  onAddChild,
}: {
  groups: TenantGroup[]
  roles: TenantRole[]
  manage: boolean
  depthMax: number
  onOpen: (g: TenantGroup) => void
  onDelete: (g: TenantGroup) => void
  onAddChild: (g: TenantGroup) => void
}) {
  const { t } = useTranslation()
  const actions = (g: TenantGroup) => (
    <>
      <Button variant="ghost" size="sm" onClick={() => onOpen(g)}>
        <span aria-hidden="true">{manage ? t("Üyeler ve roller") : t("Ayrıntı")}</span>
        <span className="sr-only">{t("“{{name}}” grubunun üyeleri ve rolleri", { name: g.name })}</span>
      </Button>
      {manage && canAddSubgroup(g.name, depthMax) && (
        <Button variant="ghost" size="sm" onClick={() => onAddChild(g)}>
          <span aria-hidden="true">{t("Alt grup")}</span>
          <span className="sr-only">{t("“{{name}}” altında grup aç", { name: g.name })}</span>
        </Button>
      )}
      {manage && (
        <Button
          variant="ghost"
          size="sm"
          className="text-destructive hover:text-destructive"
          onClick={() => onDelete(g)}
        >
          <span aria-hidden="true">{t("Sil")}</span>
          <span className="sr-only">{t("“{{name}}” grubunu sil", { name: g.name })}</span>
        </Button>
      )}
    </>
  )
  return (
    <>
      <ul className="flex flex-col divide-y rounded-lg border bg-card md:hidden" aria-label={t("Gruplar")}>
        {groups.map((g) => (
          <li key={g.name} className="flex flex-col gap-2 p-4" style={{ paddingLeft: `${1 + depth(g) * 1.25}rem` }}>
            <GroupName group={g} />
            <div className="flex flex-wrap gap-1">
              <GroupRoleBadges group={g} roles={roles} />
            </div>
            <div className="-ml-2.5 flex flex-wrap gap-1">{actions(g)}</div>
          </li>
        ))}
      </ul>
      <div className="hidden rounded-lg border bg-card md:block">
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>{t("Grup")}</TableHead>
              <TableHead>{t("Roller")}</TableHead>
              <TableHead>
                <span className="sr-only">{t("İşlemler")}</span>
              </TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {groups.map((g) => (
              <TableRow key={g.name}>
                <TableCell>
                  <span className="flex" style={{ paddingLeft: `${depth(g) * 1.5}rem` }}>
                    <GroupName group={g} />
                  </span>
                </TableCell>
                <TableCell className="whitespace-normal">
                  <span className="flex flex-wrap gap-1">
                    <GroupRoleBadges group={g} roles={roles} />
                  </span>
                </TableCell>
                <TableCell className="text-right whitespace-nowrap">{actions(g)}</TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </div>
    </>
  )
}

const depth = (g: TenantGroup) => g.name.split("/").length - 1

/** Ağaçta yalnızca son segment; tam yol ekran okuyucuya ve ipucuna (erişim listelerinde yol yazılır). */
function GroupName({ group }: { group: TenantGroup }) {
  const leaf = group.name.split("/").pop() ?? group.name
  return (
    <span className="flex min-w-0 items-center gap-1.5" title={group.name}>
      {group.parent && <CornerDownRightIcon aria-hidden className="size-3.5 shrink-0 text-muted-foreground" />}
      <span className="truncate font-mono text-sm" translate="no">
        <span aria-hidden="true">{leaf}</span>
        <span className="sr-only">{group.name}</span>
      </span>
    </span>
  )
}

function GroupRoleBadges({ group, roles }: { group: TenantGroup; roles: TenantRole[] }) {
  const { t } = useTranslation()
  if (!group.roles.length) return <span className="text-[13px] text-muted-foreground">{t("Rol verilmemiş")}</span>
  const byKey = new Map(roles.map((r) => [r.key, r]))
  return group.roles.map((key) => {
    const role = byKey.get(key)
    return (
      <StatusBadge key={key} tone="neutral">
        {role ? <RoleName role={role} /> : key}
      </StatusBadge>
    )
  })
}
