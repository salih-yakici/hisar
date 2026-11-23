import { zodResolver } from "@hookform/resolvers/zod"
import { Controller, useForm, useWatch } from "react-hook-form"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Textarea } from "@/components/ui/textarea"
import { applyServerError } from "@/lib/form-errors"
import { useResetTenantLimit, useUpdateTenantLimit } from "../hooks"
import { limitSchemaFor, type LimitFormValues } from "../schemas"
import type { OpsLimit } from "../types"
import { formatLimit, limitLabel } from "@/lib/limits/labels"
import { InlineError } from "@/components/shared/inline-error"

/** Kısıtı değiştir ya da önerilene dön: tek seferde en çok iki katı, gerekçe zorunlu (denetim kaydı). */
export function LimitDialog({
  slug,
  row,
  reset = false,
  onClose,
}: {
  slug: string
  row: OpsLimit
  reset?: boolean
  onClose: () => void
}) {
  const { t } = useTranslation()
  const set = useUpdateTenantLimit()
  const back = useResetTenantLimit()
  const mutation = reset ? back : set
  const schema = limitSchemaFor(row.max_allowed, reset)
  const form = useForm<LimitFormValues>({
    resolver: zodResolver(schema),
    defaultValues: { value: String(row.effective), reason: "" },
  })
  const values = useWatch({ control: form.control }) as LimitFormValues
  const live = schema.safeParse(values)
  const { errors } = form.formState
  // Değer hatası yazarken görünür (sınır açıklamada); sunucunun alan hatası da aynı yerde
  const valueError =
    errors.value?.message ?? (live.success ? undefined : live.error.issues.find((i) => i.path[0] === "value")?.message)
  const label = limitLabel(row.key)
  const submit = form.handleSubmit((v) => {
    const done = () => {
      toast.success(t("{{label}} güncellendi.", { label }))
      onClose()
    }
    const onError = (error: unknown) =>
      applyServerError(
        form,
        error,
        {
          limit_increase_too_large: "value",
          limit_above_model_context: "value",
          limit_invalid_value: "value",
          limit_reason_required: "reason",
        },
        ["value", "reason"]
      )
    if (reset) back.mutate({ slug, key: row.key, reason: v.reason }, { onSuccess: done, onError })
    else set.mutate({ slug, key: row.key, value: Number(v.value), reason: v.reason }, { onSuccess: done, onError })
  })
  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent>
        <form className="flex flex-col gap-4" onSubmit={(e) => void submit(e)}>
          <DialogHeader>
            <DialogTitle>{reset ? t("{{label}}: varsayılana dön", { label }) : label}</DialogTitle>
            <DialogDescription>
              {reset
                ? t("Kurum platform varsayılanını ({{value}}) izler.", { value: formatLimit(row.key, row.default) })
                : t("Şu an {{current}}. Tek seferde en çok {{max}}.", {
                    current: formatLimit(row.key, row.effective),
                    max: formatLimit(row.key, row.max_allowed),
                  })}
            </DialogDescription>
          </DialogHeader>
          {!reset && (
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="limit-value">{t("Yeni değer")}</Label>
              <Controller
                control={form.control}
                name="value"
                render={({ field }) => (
                  <Input
                    id="limit-value"
                    inputMode="numeric"
                    ref={field.ref}
                    name={field.name}
                    value={field.value}
                    onBlur={field.onBlur}
                    onChange={(e) => field.onChange(e.target.value.replace(/\D/g, ""))}
                    aria-invalid={!!valueError}
                    aria-describedby={valueError ? "limit-value-error" : undefined}
                  />
                )}
              />
              {valueError && (
                <p id="limit-value-error" className="text-label text-destructive">
                  {valueError}
                </p>
              )}
            </div>
          )}
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="limit-reason">{t("Gerekçe")}</Label>
            <Textarea
              id="limit-reason"
              rows={2}
              placeholder={t("ör. kurum uzun sözleşmelerle çalışıyor, geçmiş kırpılıyor")}
              aria-invalid={!!errors.reason}
              aria-describedby={errors.reason ? "limit-reason-error" : undefined}
              {...form.register("reason")}
            />
            {errors.reason && (
              <p id="limit-reason-error" className="text-label text-destructive">
                {t(errors.reason.message ?? "")}
              </p>
            )}
          </div>
          {errors.root && <InlineError>{errors.root.message}</InlineError>}
          <DialogFooter>
            <Button type="button" variant="outline" onClick={onClose}>
              {t("Vazgeç")}
            </Button>
            <Button type="submit" disabled={!live.success || mutation.isPending}>
              {mutation.isPending ? t("Kaydediliyor…") : t("Kaydet")}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}
