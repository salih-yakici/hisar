import { useId, useState } from "react"
import { GlobeIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { ErrorState } from "@/components/shared/error-state"
import { FormField } from "@/components/shared/form-field"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { Button } from "@/components/ui/button"
import { NativeSelect } from "@/components/ui/native-select"
import { errorMessage } from "@/lib/errors"
import { timeZoneNames } from "@/lib/format"
import { useUpdateTimezone, useTenant } from "../hooks/use-tenant"

/**
 * Kurumun saat dilimi (DZ3 A5): görevlerin zamanlaması, günlük görev kotası, kişinin aylık bütçesi, analitikteki gün
 * ve saat bu dilimle. Yalnızca `platform.settings.manage` iznine gösterilir (Ayarlar › Kurum). Değişiklik bir sonraki gün / ay sınırından etkili; görevler yeni dilimle yeniden kurulur.
 */
export function TimezoneSettings() {
  const tenant = useTenant()
  if (tenant.isPending) return <LoadingSkeleton rows={1} />
  if (tenant.isError) return <ErrorState error={tenant.error} onRetry={() => void tenant.refetch()} />
  return <TimezoneForm key={tenant.data.timezone} current={tenant.data.timezone} />
}

function TimezoneForm({ current }: { current: string }) {
  const { t } = useTranslation()
  const save = useUpdateTimezone()
  const [zone, setZone] = useState(current)
  const selectId = useId()

  async function onSave() {
    try {
      await save.mutateAsync(zone)
      toast.success(t("Saat dilimi kaydedildi; görevler yeni dilimle yeniden kuruluyor."))
    } catch {
      // hata aşağıda
    }
  }

  return (
    <section aria-labelledby="tenant-timezone-title" className="flex flex-col gap-4 rounded-xl border bg-card p-5">
      <div className="flex items-start gap-4">
        <span className="flex size-11 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary">
          <GlobeIcon aria-hidden className="size-5" />
        </span>
        <div className="flex min-w-0 flex-col gap-0.5">
          <h2 id="tenant-timezone-title" className="text-base font-semibold">
            {t("Saat dilimi")}
          </h2>
          <p className="text-sm text-muted-foreground">
            {t(
              "Görevlerin çalışma saati, günlük görev sınırı, aylık kullanım dönemi ve analitikteki gün ve saat bu dilimle hesaplanır. Değişiklik bir sonraki gün ya da ay başından geçerli olur."
            )}
          </p>
        </div>
      </div>
      <div className="flex flex-wrap items-end gap-3">
        <div className="min-w-64">
          <FormField
            id={selectId}
            label={t("Kurumun saat dilimi")}
            error={save.isError ? errorMessage(save.error) : undefined}
          >
            {(aria) => (
              <NativeSelect
                id={selectId}
                {...aria}
                value={zone}
                disabled={save.isPending}
                onChange={(e) => setZone(e.target.value)}
                translate="no"
              >
                {timeZoneNames(current).map((name) => (
                  <option key={name} value={name}>
                    {name}
                  </option>
                ))}
              </NativeSelect>
            )}
          </FormField>
        </div>
        <Button onClick={() => void onSave()} disabled={zone === current || save.isPending}>
          {t("Kaydet")}
        </Button>
      </div>
    </section>
  )
}
