import { zodResolver } from "@hookform/resolvers/zod"
import { useId } from "react"
import { Controller, useForm } from "react-hook-form"
import { useTranslation } from "react-i18next"

import { FormField } from "@/components/shared/form-field"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Switch } from "@/components/ui/switch"
import { lexiconSchema, type LexiconForm, toLexiconBody } from "../schemas"
import type { LexiconInput, LexiconKind } from "../types"
import { InlineError } from "@/components/shared/inline-error"

/** Sözlük kaydı ekleme / düzenleme (tek sütun form; DNA › Formlar). */
export function LexiconEntryForm({
  kind,
  initial,
  submitLabel,
  pending,
  error,
  onSubmit,
  onCancel,
}: {
  kind: LexiconKind
  initial?: Partial<LexiconForm>
  submitLabel: string
  pending: boolean
  error: unknown
  /** Kayıt başarılı olunca `done` çağrılır; hata `error` ile formun altında. */
  onSubmit: (body: LexiconInput, done: () => void) => void
  onCancel?: () => void
}) {
  const { t } = useTranslation()
  const id = useId()
  const form = useForm<LexiconForm>({
    resolver: zodResolver(lexiconSchema),
    defaultValues: { kind, term: "", reading: "", caseSensitive: false, note: "", ...initial },
  })
  const { errors } = form.formState
  const submit = form.handleSubmit((v) =>
    onSubmit(toLexiconBody(v), () => {
      if (!initial) form.reset({ kind, term: "", reading: "", caseSensitive: false, note: "" })
    })
  )
  const tts = kind === "tts"
  return (
    <form onSubmit={(e) => void submit(e)} noValidate className="flex flex-col gap-3">
      <div className="grid gap-3 sm:grid-cols-2">
        <FormField
          id={`${id}-term`}
          label={t("Yazılış")}
          error={errors.term?.message}
          help={tts ? t("Metinde geçtiği gibi, ör. EFT, rica") : t("ör. KVKK, Fabreon, ürün adı")}
        >
          {(aria) => <Input id={`${id}-term`} autoComplete="off" {...aria} {...form.register("term")} />}
        </FormField>
        {tts ? (
          <FormField
            id={`${id}-reading`}
            label={t("Okunuş")}
            error={errors.reading?.message}
            help={t("Nasıl duyulmalı, ör. E F T, ridja")}
          >
            {(aria) => <Input id={`${id}-reading`} autoComplete="off" {...aria} {...form.register("reading")} />}
          </FormField>
        ) : (
          <FormField id={`${id}-note`} label={t("Not (isteğe bağlı)")} error={errors.note?.message}>
            {(aria) => <Input id={`${id}-note`} {...aria} {...form.register("note")} />}
          </FormField>
        )}
      </div>
      {tts && (
        <div className="grid gap-3 sm:grid-cols-2">
          <FormField id={`${id}-note`} label={t("Not (isteğe bağlı)")} error={errors.note?.message}>
            {(aria) => <Input id={`${id}-note`} {...aria} {...form.register("note")} />}
          </FormField>
          <div className="flex flex-col gap-1.5">
            <span className="text-sm font-medium" aria-hidden>
              {t("Büyük / küçük harf")}
            </span>
            <div className="flex h-9 items-center gap-2">
              <Controller
                control={form.control}
                name="caseSensitive"
                render={({ field }) => (
                  <Switch aria-label={t("Büyük / küçük harf")} checked={field.value} onCheckedChange={field.onChange} />
                )}
              />
              <span className="text-xs text-muted-foreground">{t("Açıksa yalnızca tam bu yazılış eşleşir")}</span>
            </div>
          </div>
        </div>
      )}
      {!!error && <InlineError error={error} />}
      <div className="flex flex-wrap gap-2">
        <Button type="submit" disabled={pending}>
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
