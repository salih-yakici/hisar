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
import { applyServerError } from "@/lib/form-errors"
import { useSetPresentationsAllowed, useTenantMe } from "../hooks"
import { presentationsSettingSchema, toPresentationsSettingBody, type PresentationsSettingValues } from "../schemas"

const FIELDS = ["reason"] as const

/**
 * Kurumda sunum hazırlama (GY 9c, kabul 10): kurumun bütün asistanlarında ve genel sohbette sunumu açar ya da kapatır;
 * asistanlardaki seçim saklanır. Değer `/tenants/me` `limits.presentations_allowed`, yazma
 * `PUT /tenants/me/presentations`; açma ve kapama onaysız (veri binadan çıkmaz), gerekçe isteğe bağlı, denetim
 * kaydında. `canEdit`: `docgen.templates.manage`. `disabledBy`: kurulumda sunum motoru kapalıyken anahtarı
 * pasifleştiren notun kimliği. Kodla üretilen .pptx bu anahtarın kapsamında değil (kayıt §23): not açıkça yazar.
 */
export function PresentationsSwitch({ canEdit, disabledBy }: { canEdit: boolean; disabledBy?: string }) {
  const tenant = useTenantMe()
  if (tenant.isPending) return <LoadingSkeleton rows={1} />
  if (tenant.isError) return <ErrorState error={tenant.error} onRetry={() => void tenant.refetch()} />
  return (
    <SwitchForm
      allowed={!!tenant.data.limits.presentations_allowed}
      canEdit={canEdit && !disabledBy}
      disabledBy={disabledBy}
    />
  )
}

function SwitchForm({ allowed, canEdit, disabledBy }: { allowed: boolean; canEdit: boolean; disabledBy?: string }) {
  const { t } = useTranslation()
  const id = useId()
  const save = useSetPresentationsAllowed()
  const form = useForm<PresentationsSettingValues>({
    resolver: zodResolver(presentationsSettingSchema),
    defaultValues: { allowed, reason: "" },
  })
  const { errors, isDirty } = form.formState
  const on = useWatch({ control: form.control, name: "allowed" })

  const onSubmit = form.handleSubmit((values) =>
    save.mutate(toPresentationsSettingBody(values), {
      onSuccess: (saved) => {
        form.reset({ allowed: saved.allowed, reason: "" })
        toast.success(saved.allowed ? t("Sunum hazırlama açıldı.") : t("Sunum hazırlama kapatıldı."))
      },
      onError: (error) => applyServerError(form, error, {}, FIELDS),
    })
  )

  const describedBy = [`${id}-description`, disabledBy].filter(Boolean).join(" ")
  return (
    <form
      onSubmit={onSubmit}
      noValidate
      aria-label={t("Kurumda sunum hazırlama")}
      className="flex flex-col gap-3 rounded-lg border bg-card p-4"
    >
      <div className="flex items-start justify-between gap-4">
        <div className="flex min-w-0 flex-col gap-1">
          <label htmlFor={`${id}-allowed`} className="text-sm font-medium">
            {t("Kurumda sunum hazırlama")}
          </label>
          <p id={`${id}-description`} className="text-label break-words text-muted-foreground">
            {on
              ? t("Açık. Sunum hazırla seçili asistanlar ve sunumu açık genel sohbet sunum hazırlar.")
              : t("Kapalı. Hiçbir asistan sunum hazırlamaz; asistanlardaki seçim saklanır, açılınca geri gelir.")}
          </p>
        </div>
        <Controller
          control={form.control}
          name="allowed"
          render={({ field }) => (
            <Switch
              id={`${id}-allowed`}
              aria-describedby={describedBy}
              checked={field.value}
              onCheckedChange={field.onChange}
              onBlur={field.onBlur}
              disabled={!canEdit || save.isPending}
              className="mt-0.5 shrink-0"
            />
          )}
        />
      </div>
      <p className="rounded-lg bg-secondary/60 px-3 py-2 text-label break-words">
        {t(
          "Bu anahtar kodla üretilen dosyaları kapsamaz: kod çalıştırma açık asistanlar kodla dosya (.pptx dahil) üretebilir; onu kod çalıştırma anahtarı kapatır."
        )}
      </p>
      {!canEdit && !disabledBy && (
        <p className="text-label text-muted-foreground">
          {t("Bu ayarı sunum şablonlarını yönetme izni olan kişi değiştirir.")}
        </p>
      )}
      {canEdit && isDirty && (
        <div className="flex flex-col gap-3">
          <FormField
            id={`${id}-reason`}
            label={t("Gerekçe (isteğe bağlı)")}
            error={errors.reason?.message}
            help={t("Denetim kaydına yazılır.")}
          >
            {(aria) => <Input id={`${id}-reason`} disabled={save.isPending} {...aria} {...form.register("reason")} />}
          </FormField>
          {errors.root && <InlineError className="text-sm">{errors.root.message}</InlineError>}
          <div className="flex flex-wrap justify-end gap-3">
            <Button type="button" variant="ghost" disabled={save.isPending} onClick={() => form.reset()}>
              {t("Vazgeç")}
            </Button>
            <Button type="submit" disabled={save.isPending}>
              {save.isPending ? t("Kaydediliyor…") : t("Kaydet")}
            </Button>
          </div>
        </div>
      )}
    </form>
  )
}
