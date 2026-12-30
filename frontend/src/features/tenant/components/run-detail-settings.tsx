import { useId } from "react"
import { zodResolver } from "@hookform/resolvers/zod"
import { Controller, useForm, useWatch } from "react-hook-form"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { ErrorState } from "@/components/shared/error-state"
import { FormField } from "@/components/shared/form-field"
import { InlineError } from "@/components/shared/inline-error"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Switch } from "@/components/ui/switch"
import { messageForCode } from "@/lib/errors"
import { applyServerError } from "@/lib/form-errors"
import { formatNumber } from "@/lib/format"
import { TENANT_LIMITS_DEFAULT } from "@/lib/tenant-limits/defaults"
import { useTenantLimits } from "@/lib/tenant-limits/hooks"
import { useRunDetailSettings, useSaveRunDetail } from "../hooks/use-tenant"
import { runDetailSchemaFor } from "../schemas"
import type { RunDetailSettings as Settings } from "../types"

/**
 * Koşu ayrıntısı kaydı (KAY, ADR-112, Ayarlar › Kurum): varsayılan kapalı, açmak ve süre kurumun kararı. Açma anahtarı
 * kaydedilmeden önce uyarıyı gösterir. Yalnız `analytics.run_detail.settings` iznine; `installed`: kurulum anahtarı.
 */
export function RunDetailSettings({ installed }: { installed: boolean }) {
  const settings = useRunDetailSettings()
  const titleId = useId()
  const { t } = useTranslation()
  return (
    <section aria-labelledby={titleId} className="flex flex-col gap-4 rounded-xl border bg-card p-5 shadow-xs">
      {settings.isSuccess ? (
        <SettingsForm titleId={titleId} saved={settings.data} installed={installed} />
      ) : (
        <>
          <h2 id={titleId} className="text-base font-semibold">
            {t("Koşu ayrıntısı kaydı")}
          </h2>
          {settings.isPending ? (
            <LoadingSkeleton rows={2} />
          ) : (
            <ErrorState error={settings.error} onRetry={() => void settings.refetch()} />
          )}
        </>
      )}
    </section>
  )
}

const valuesOf = ({ allowed, retention_days }: Settings) => ({ allowed, retention_days })

function SettingsForm({ titleId, saved, installed }: { titleId: string; saved: Settings; installed: boolean }) {
  const { t } = useTranslation()
  const id = useId()
  const save = useSaveRunDetail()
  const taskDays = useTenantLimits().api_run_retention_days
  const form = useForm({
    resolver: zodResolver(runDetailSchemaFor(saved.retention_min, saved.retention_max)),
    defaultValues: valuesOf(saved),
  })
  const { errors, isDirty } = form.formState
  const on = useWatch({ control: form.control, name: "allowed" })

  const onSubmit = form.handleSubmit((values) =>
    save.mutate(values, {
      onSuccess: (next) => {
        form.reset(valuesOf(next))
        toast.success(
          next.allowed === saved.allowed
            ? t("Saklama süresi kaydedildi.")
            : next.allowed
              ? t("Koşu ayrıntısı kaydı açıldı.")
              : t("Koşu ayrıntısı kaydı kapatıldı.")
        )
      },
      onError: (error) => applyServerError(form, error, {}, ["retention_days"]),
    })
  )

  return (
    <form onSubmit={onSubmit} noValidate aria-labelledby={titleId} className="flex flex-col gap-4">
      <div className="flex items-start justify-between gap-4">
        <div className="flex min-w-0 flex-col gap-0.5">
          <h2 id={titleId} className="text-base font-semibold">
            {t("Koşu ayrıntısı kaydı")}
          </h2>
          <p id={`${id}-description`} className="text-sm text-muted-foreground">
            {t(
              "Açıkken asistanların çalıştırdığı komut, yaptığı arama, bağlı sisteme gönderdiği bilgi ve sonucun başı saklanır. Kullanıcının sorusu ve asistanın cevabı bu kayda yazılmaz."
            )}
          </p>
        </div>
        <Controller
          control={form.control}
          name="allowed"
          render={({ field }) => (
            <Switch
              aria-labelledby={titleId}
              aria-describedby={installed ? `${id}-description` : `${id}-description ${id}-closed`}
              checked={field.value}
              onCheckedChange={(next) => {
                // Gizlenen alanda yarım kalan gün kaydı engellemesin
                if (!next) form.resetField("retention_days")
                field.onChange(next)
              }}
              onBlur={field.onBlur}
              // Kurulumda kapalıyken açılamaz; önceden açılmış kayıt kapatılabilir
              disabled={save.isPending || (!installed && !saved.allowed)}
              className="mt-0.5 shrink-0"
            />
          )}
        />
      </div>
      {!installed && (
        <p id={`${id}-closed`} className="rounded-lg bg-secondary/60 px-3 py-2 text-label">
          {messageForCode("run_detail_disabled")}
        </p>
      )}
      {on && (
        <>
          <div className="grid gap-4 border-t pt-4 sm:grid-cols-2">
            <FormField
              id={`${id}-days`}
              label={t("Saklama süresi (gün)")}
              error={errors.retention_days?.message}
              help={t("{{min}}–{{max}} arası, varsayılan {{default}}. Süre dolunca silinir.", {
                min: formatNumber(saved.retention_min),
                max: formatNumber(saved.retention_max),
                default: formatNumber(TENANT_LIMITS_DEFAULT.run_detail_retention_days),
              })}
            >
              {(aria) => (
                <Input
                  id={`${id}-days`}
                  type="number"
                  inputMode="numeric"
                  min={saved.retention_min}
                  max={saved.retention_max}
                  disabled={save.isPending}
                  className="w-28 tabular-nums"
                  {...aria}
                  {...form.register("retention_days", { valueAsNumber: true })}
                />
              )}
            </FormField>
            <div className="flex flex-col gap-1.5 text-sm">
              <h3 className="font-medium">{t("Kim görebilir")}</h3>
              <p>{t('"Koşu ayrıntısını görür" izni olan roller. Başlangıçta yalnız kurum sahibi.')}</p>
              <p className="text-label text-muted-foreground">{t("Her açılış denetim kaydına yazılır.")}</p>
            </div>
          </div>
          <div role="note" className="rounded-lg border border-warning/30 bg-warning/10 px-3 py-2 text-sm">
            <p className="font-medium">{t("Açmadan önce")}</p>
            <p>
              {t(
                "TC kimlik no, IBAN, kart no, telefon ve e-posta maskelenir. Metnin içinde geçen kişi adları ya da koda yazılmış parolalar maskeden kaçabilir. Komut ve aramalar, çalışanın ne sorduğunu dolaylı olarak gösterebilir; çalışanlarını bilgilendirmen gerekir."
              )}
            </p>
          </div>
          <div className="flex flex-col gap-1 text-label text-muted-foreground">
            <p>
              {t(
                "Kayıt açıldığı andan sonraki koşuları kapsar. Kapatırsan yeni kayıt yazılmaz; var olanlar süresi dolana kadar görülebilir, sonra silinir."
              )}
            </p>
            <p>{t("Çalışan sohbetini silse de kayıt süresi dolana kadar kalır.")}</p>
            <p>
              {t("Görev koşularının ayrıntısı, görev kaydıyla birlikte silinir (şu an {{days}} gün).", {
                days: formatNumber(taskDays),
              })}
            </p>
          </div>
        </>
      )}
      {errors.root && <InlineError className="text-sm">{errors.root.message}</InlineError>}
      {isDirty && (
        <div className="flex flex-wrap justify-end gap-3">
          <Button type="button" variant="ghost" disabled={save.isPending} onClick={() => form.reset()}>
            {t("Vazgeç")}
          </Button>
          <Button type="submit" disabled={save.isPending}>
            {save.isPending ? t("Kaydediliyor…") : t("Kaydet")}
          </Button>
        </div>
      )}
    </form>
  )
}
