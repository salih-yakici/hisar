import { zodResolver } from "@hookform/resolvers/zod"
import { useId } from "react"
import { useForm } from "react-hook-form"
import { useTranslation } from "react-i18next"

import { FormField } from "@/components/shared/form-field"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { NativeSelect } from "@/components/ui/native-select"
import { Textarea } from "@/components/ui/textarea"
import { batchSchema, toBatchBody, type BatchForm } from "@/features/voice/schemas"
import type { BatchInput } from "@/features/voice/types"
import { InlineError } from "@/components/shared/inline-error"
import { QUESTIONS_MAX } from "@/features/voice/schemas"

/** Yeni toplu iş (tek sütun form; DNA › Formlar). Kayıtlar oluşturduktan sonra işin sayfasında eklenir. */
export function BatchFormView({
  pending,
  error,
  onSubmit,
  onCancel,
}: {
  pending: boolean
  error: unknown
  onSubmit: (body: BatchInput) => Promise<unknown>
  onCancel: () => void
}) {
  const { t } = useTranslation()
  const id = useId()
  const form = useForm<BatchForm>({
    resolver: zodResolver(batchSchema),
    defaultValues: { name: "", language: "tr", questions: "", night: false },
  })
  const { errors } = form.formState
  const submit = form.handleSubmit(async (v) => {
    try {
      await onSubmit(toBatchBody(v))
    } catch {
      // hata aşağıda
    }
  })
  return (
    <form onSubmit={(e) => void submit(e)} noValidate className="flex flex-col gap-4 rounded-xl border bg-card p-5">
      <div className="grid gap-3 sm:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
        <FormField id={`${id}-name`} label={t("İşin adı")} error={errors.name?.message} help={t("ör. Ekim çağrıları")}>
          {(aria) => <Input id={`${id}-name`} autoComplete="off" {...aria} {...form.register("name")} />}
        </FormField>
        <FormField id={`${id}-language`} label={t("Konuşma dili")}>
          {(aria) => (
            <NativeSelect id={`${id}-language`} {...aria} {...form.register("language")}>
              <option value="tr">{t("Türkçe")}</option>
              <option value="en">{t("İngilizce")}</option>
              <option value="auto">{t("Kendisi algılasın")}</option>
            </NativeSelect>
          )}
        </FormField>
      </div>
      <FormField
        id={`${id}-questions`}
        label={t("Her kayıtta sorulacaklar (isteğe bağlı)")}
        error={errors.questions?.message}
        help={t("Her satıra bir soru, en çok {{max}}. ör. Müşteri iptal istedi mi?", { max: QUESTIONS_MAX })}
      >
        {(aria) => <Textarea id={`${id}-questions`} rows={3} {...aria} {...form.register("questions")} />}
      </FormField>
      <label className="flex min-h-6 items-start gap-2 text-sm">
        <input type="checkbox" className="mt-0.5 size-4 accent-voice" {...form.register("night")} />
        <span>
          {t("Gece işle")}
          <span className="block text-xs text-muted-foreground">
            {t("İş gece penceresinde başlar; gündüz ekran kartı sohbete kalır.")}
          </span>
        </span>
      </label>
      {error != null && <InlineError error={error} />}
      <div className="flex flex-wrap gap-2">
        <Button type="submit" disabled={pending} className="bg-voice text-voice-foreground hover:bg-voice/90">
          {pending ? t("Oluşturuluyor…") : t("Oluştur ve kayıt ekle")}
        </Button>
        <Button type="button" variant="ghost" onClick={onCancel}>
          {t("Vazgeç")}
        </Button>
      </div>
    </form>
  )
}
