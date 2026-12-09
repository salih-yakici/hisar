/** Koruma › Profiller: liste ya da düzenleyici (adreste `profile`: kimlik ya da `new`). Profil seçilmemiş asistana ve
 * asistansız çağrıya kurum varsayılanı uygulanır. */
import { PlusIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { Button } from "@/components/ui/button"
import { formatNumber } from "@/lib/format"
import { useTenantLimits } from "@/lib/tenant-limits/hooks"
import { useGuardFloor, useGuardProfiles, useGuardStatus } from "../hooks/use-guard"
import { ProfileEditor } from "./profile-editor"
import { ProfilesTable } from "./profiles-table"

export const NEW_PROFILE = "new"

export function ProfilesPanel({
  editing,
  onEdit,
  usage,
  canManage,
}: {
  /** Düzenlenen profilin kimliği ya da `NEW_PROFILE` */
  editing?: string
  onEdit: (id: string | undefined) => void
  usage?: Record<string, number>
  canManage: boolean
}) {
  const { t } = useTranslation()
  const limits = useTenantLimits()
  const profiles = useGuardProfiles()
  const floor = useGuardFloor()
  const status = useGuardStatus()
  const queries = [profiles, floor, status]
  const failed = queries.find((q) => q.isError)
  if (failed) return <ErrorState error={failed.error} onRetry={() => queries.forEach((q) => void q.refetch())} />
  if (!profiles.data || !floor.data || !status.data) return <LoadingSkeleton rows={5} />

  const max = limits.guard_profiles_per_tenant
  const full = profiles.data.length >= max
  const back = () => onEdit(undefined)
  if (editing) {
    const profile = profiles.data.find((p) => p.id === editing)
    if (editing !== NEW_PROFILE && !profile)
      return (
        <EmptyState
          description={t("Profil bulunamadı; silinmiş olabilir. Listeye dönüp başka bir profil seç.")}
          action={<Button onClick={back}>{t("Profillere dön")}</Button>}
        />
      )
    return (
      <ProfileEditor
        key={editing}
        profile={profile}
        profiles={profiles.data}
        floor={floor.data.rules}
        status={status.data}
        canManage={canManage}
        onDone={back}
      />
    )
  }

  const create = canManage && (
    <Button type="button" onClick={() => onEdit(NEW_PROFILE)} disabled={full}>
      <PlusIcon aria-hidden /> {t("Yeni profil")}
    </Button>
  )
  if (profiles.data.length === 0)
    return (
      <EmptyState
        description={t(
          "Henüz koruma profili yok. İlk profili oluştur; profil seçilmemiş asistanlar ve API çağrıları ona göre denetlenir."
        )}
        action={create || undefined}
      />
    )
  const fallback = profiles.data.find((p) => p.is_default)
  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="max-w-prose text-sm text-muted-foreground">
          {fallback
            ? t(
                "Profil seçilmemiş asistanlara ve API çağrılarına “{{name}}” uygulanır. Taban kuralları her profilde geçerli.",
                {
                  name: fallback.name,
                }
              )
            : t("Taban kuralları her profilde geçerli.")}
        </p>
        <div className="flex flex-col items-end gap-1">
          {create}
          {canManage && full && (
            <span className="text-xs text-muted-foreground">
              {t("En fazla {{max}} profil.", { max: formatNumber(max) })}
            </span>
          )}
        </div>
      </div>
      <ProfilesTable profiles={profiles.data} usage={usage} canManage={canManage} onEdit={onEdit} />
    </div>
  )
}
