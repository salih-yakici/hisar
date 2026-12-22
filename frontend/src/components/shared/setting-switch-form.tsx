import { useId, type ReactNode } from "react"
import { zodResolver } from "@hookform/resolvers/zod"
import { Controller, useForm, useWatch } from "react-hook-form"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { FormField } from "@/components/shared/form-field"
import { InlineError } from "@/components/shared/inline-error"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Switch } from "@/components/ui/switch"
import { flagSettingSchema, toFlagSettingBody, type FlagSettingBody, type FlagSettingValues } from "@/lib/flag-setting"
import { applyServerError } from "@/lib/form-errors"

const FIELDS = ["reason"] as const

/** Kaydetme çağrısı (TanStack Query `useMutation` sonucu bu biçimi karşılar). */
interface FlagSave {
  isPending: boolean
  mutate: (
    body: FlagSettingBody,
    options: { onSuccess: (saved: { allowed: boolean }) => void; onError: (error: unknown) => void }
  ) => void
}

/**
 * Kurumun açık / kapalı anahtarı (sunum hazırlama GY 9c, sohbette resim GR): anahtar, duruma göre açıklama, sabit not,
 * değişince isteğe bağlı gerekçe (denetim kaydına) ve Kaydet / Vazgeç. Açma ve kapama onaysız; yetki backend'de,
 * `canEdit` yalnızca görünüm. `disabledBy`: anahtarı pasifleştiren notun kimliği (çağıranın çizdiği).
 */
export function SettingSwitchForm({
  title,
  allowed,
  canEdit,
  description,
  note,
  readOnlyNote,
  disabledBy,
  save,
  savedText,
}: {
  title: string
  allowed: boolean
  canEdit: boolean
  /** Anahtarın o anki hâline göre açıklama */
  description: (on: boolean) => string
  /** Açıklamanın altında sabit not */
  note: ReactNode
  /** Yetkisiz kişiye kimin değiştirdiği */
  readOnlyNote: string
  disabledBy?: string
  save: FlagSave
  savedText: (allowed: boolean) => string
}) {
  const { t } = useTranslation()
  const id = useId()
  const form = useForm<FlagSettingValues>({
    resolver: zodResolver(flagSettingSchema),
    defaultValues: { allowed, reason: "" },
  })
  const { errors, isDirty } = form.formState
  const on = useWatch({ control: form.control, name: "allowed" })

  const onSubmit = form.handleSubmit((values) =>
    save.mutate(toFlagSettingBody(values), {
      onSuccess: (saved) => {
        form.reset({ allowed: saved.allowed, reason: "" })
        toast.success(savedText(saved.allowed))
      },
      onError: (error) => applyServerError(form, error, {}, FIELDS),
    })
  )

  const describedBy = [`${id}-description`, disabledBy].filter(Boolean).join(" ")
  return (
    <form
      onSubmit={onSubmit}
      noValidate
      aria-label={title}
      className="flex flex-col gap-3 rounded-lg border bg-card p-4"
    >
      <div className="flex items-start justify-between gap-4">
        <div className="flex min-w-0 flex-col gap-1">
          <label htmlFor={`${id}-allowed`} className="text-sm font-medium">
            {title}
          </label>
          <p id={`${id}-description`} className="text-label break-words text-muted-foreground">
            {description(on)}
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
      <p className="rounded-lg bg-secondary/60 px-3 py-2 text-label break-words">{note}</p>
      {!canEdit && !disabledBy && <p className="text-label text-muted-foreground">{readOnlyNote}</p>}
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
