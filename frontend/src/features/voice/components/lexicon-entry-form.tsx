import { zodResolver } from "@hookform/resolvers/zod"
import { useId } from "react"
import { Controller, useForm } from "react-hook-form"
import { useTranslation } from "react-i18next"

import { FormField } from "@/components/shared/form-field"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Switch } from "@/components/ui/switch"
import { errorMessage } from "@/lib/errors"
import { lexiconSchema, type LexiconForm, toLexiconBody } from "../schemas"
import type { LexiconInput, LexiconKind } from "../types"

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
  onSubmit: (body: LexiconInput) => Promise<unknown>
  onCancel?: () => void
}) {
  const { t } = useTranslation()
  const id = useId()
  const form = useForm<LexiconForm>({
    resolver: zodResolver(lexiconSchema),
    defaultValues: { kind, term: "", reading: "", caseSensitive: false, note: "", ...initial },
  })
  const { errors } = form.formState
  const submit = form.handleSubmit(async (v) => {
    try {
      await onSubmit(toLexiconBody(v))
      if (!initial) form.reset({ kind, term: "", reading: "", caseSensitive: false, note: "" })
    } catch {
      // hata aşağıda
    }
  })
  const tts = kind === "tts"
  return (
    <form onSubmit={(e) => void submit(e)} noValidate className="flex flex-col gap-3">
      <div className="grid gap-3 sm:grid-cols-2">
        <FormField
          id={`${id}-term`}
          label={t("Yazılış")}
          error={errors.term?.message}
          help={tts ? t("Metinde geçtiği gibi, ör. Maxi, TL") : t("ör. KVKK, Fabreon, ürün adı")}
        >
          {(aria) => <Input id={`${id}-term`} autoComplete="off" {...aria} {...form.register("term")} />}
        </FormField>
        {tts ? (
          <FormField
            id={`${id}-reading`}
            label={t("Okunuş")}
            error={errors.reading?.message}
            help={t("Nasıl duyulmalı, ör. maksi, Türk lirası")}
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
      {!!error && (
        <p role="alert" className="text-sm text-destructive">
          {errorMessage(error)}
        </p>
      )}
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
