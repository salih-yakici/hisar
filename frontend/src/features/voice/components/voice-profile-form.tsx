import { zodResolver } from "@hookform/resolvers/zod"
import { useId } from "react"
import { Controller, useForm } from "react-hook-form"
import { useTranslation } from "react-i18next"

import { FormField } from "@/components/shared/form-field"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { errorMessage } from "@/lib/errors"
import { useApiKeyNames } from "../hooks/use-library"
import { toVoiceBody, voiceProfileSchema, type VoiceProfileForm } from "../schemas"
import type { VoiceProfileInput } from "../types"

/** Kurum sesi oluşturma / düzenleme (tek sütun form; DNA › Formlar). İzinli anahtarlar kurumun API anahtarlarından. */
export function VoiceProfileFormView({
  initial,
  submitLabel,
  pending,
  error,
  onSubmit,
  onCancel,
}: {
  initial?: VoiceProfileForm
  submitLabel: string
  pending: boolean
  error: unknown
  onSubmit: (body: VoiceProfileInput) => Promise<unknown>
  onCancel?: () => void
}) {
  const { t } = useTranslation()
  const id = useId()
  const keys = useApiKeyNames()
  const form = useForm<VoiceProfileForm>({
    resolver: zodResolver(voiceProfileSchema),
    defaultValues: initial ?? { name: "", ownerName: "", description: "", allowedKeys: [] },
  })
  const { errors } = form.formState
  const submit = form.handleSubmit(async (v) => {
    try {
      await onSubmit(toVoiceBody(v))
    } catch {
      // hata aşağıda
    }
  })
  const keyNames = keys.data ?? []
  return (
    <form onSubmit={(e) => void submit(e)} noValidate className="flex flex-col gap-4">
      <div className="grid gap-3 sm:grid-cols-2">
        <FormField id={`${id}-name`} label={t("Sesin adı")} error={errors.name?.message} help={t("ör. Duyuru sesi")}>
          {(aria) => <Input id={`${id}-name`} autoComplete="off" {...aria} {...form.register("name")} />}
        </FormField>
        <FormField
          id={`${id}-owner`}
          label={t("Ses sahibi")}
          error={errors.ownerName?.message}
          help={t("Sesi kopyalanacak kişinin adı soyadı; rıza sayfasında görünür")}
        >
          {(aria) => <Input id={`${id}-owner`} autoComplete="off" {...aria} {...form.register("ownerName")} />}
        </FormField>
      </div>
      <FormField
        id={`${id}-description`}
        label={t("Açıklama (isteğe bağlı)")}
        error={errors.description?.message}
        help={t("Nerede kullanılacak, ör. çağrı merkezi karşılama")}
      >
        {(aria) => <Input id={`${id}-description`} {...aria} {...form.register("description")} />}
      </FormField>
      <fieldset className="flex flex-col gap-2">
        <legend className="text-sm font-medium">{t("Hangi API anahtarları kullanabilir")}</legend>
        <p className="text-xs text-muted-foreground">
          {t("Hiçbiri seçilmezse kurumun bütün anahtarları. Portal üyeleri (Ses Stüdyosu) her zaman kullanabilir.")}
        </p>
        <Controller
          control={form.control}
          name="allowedKeys"
          render={({ field }) =>
            keyNames.length === 0 ? (
              <p className="text-sm text-muted-foreground">{t("Kurumda henüz API anahtarı yok.")}</p>
            ) : (
              <div className="flex flex-wrap gap-x-4 gap-y-2">
                {keyNames.map((name) => (
                  <label key={name} className="flex min-h-6 items-center gap-2 text-sm" translate="no">
                    <input
                      type="checkbox"
                      className="size-4 accent-voice"
                      checked={field.value.includes(name)}
                      onChange={(e) =>
                        field.onChange(
                          e.target.checked ? [...field.value, name] : field.value.filter((k) => k !== name)
                        )
                      }
                    />
                    {name}
                  </label>
                ))}
              </div>
            )
          }
        />
        {errors.allowedKeys?.message && <p className="text-sm text-destructive">{t(errors.allowedKeys.message)}</p>}
      </fieldset>
      {error != null && (
        <p role="alert" className="text-sm text-destructive">
          {errorMessage(error)}
        </p>
      )}
      <div className="flex flex-wrap gap-2">
        <Button type="submit" disabled={pending} className="bg-voice text-voice-foreground hover:bg-voice/90">
          {submitLabel}
        </Button>
        {onCancel && (
          <Button type="button" variant="ghost" onClick={onCancel}>
            {t("Vazgeç")}
          </Button>
        )}
      </div>
    </form>
  )
}
