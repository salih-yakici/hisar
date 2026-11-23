import { useId, useState } from "react"
import { zodResolver } from "@hookform/resolvers/zod"
import { useForm, useWatch } from "react-hook-form"
import { useTranslation } from "react-i18next"
import { z } from "zod"

import { InlineError } from "@/components/shared/inline-error"

import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Textarea } from "@/components/ui/textarea"
import { translate } from "@/lib/i18n"

/** Bir argümanın düzenlenen metni: metin olduğu gibi, sayı / evet-hayır / iç içe değer JSON olarak. */
const asText = (v: unknown) => (typeof v === "string" ? v : JSON.stringify(v, null, 2))

function parseJson(raw: string): { ok: true; value: unknown } | { ok: false } {
  try {
    return { ok: true, value: JSON.parse(raw) }
  } catch {
    return { ok: false }
  }
}

/** Argüman türüne uyuyor mu: sayı alanı sayı, evet-hayır alanı true / false, öteki (nesne, liste) geçerli JSON. */
function fits(original: unknown, raw: string): boolean {
  const parsed = parseJson(raw)
  if (!parsed.ok) return false
  if (typeof original === "number") return typeof parsed.value === "number"
  if (typeof original === "boolean") return typeof parsed.value === "boolean"
  return true
}

/** Şema argüman türlerinden kurulur; çıktı aracın beklediği argüman nesnesi (alan adları sırayla, `values.i`). */
const actionEditSchema = (entries: [string, unknown][]) =>
  z
    .object({ values: z.array(z.string()) })
    .superRefine((v, ctx) =>
      entries.forEach(([field, original], i) => {
        if (typeof original !== "string" && !fits(original, v.values[i] ?? ""))
          ctx.addIssue({
            code: "custom",
            path: ["values", i],
            message: translate("“{{field}}” geçerli bir değer değil (sayı, true / false ya da JSON).", { field }),
          })
      })
    )
    .transform((v) =>
      Object.fromEntries(
        entries.map(([field, original], i) => {
          const raw = v.values[i] ?? ""
          const parsed = parseJson(raw)
          return [field, typeof original === "string" || !parsed.ok ? raw : parsed.value]
        })
      )
    )

type ActionEditForm = { values: string[] }

/** Onay kartında "Düzenle" (OT O4, ADR-076): argümanlar türüne göre düzenlenir; düzenlenen hâl çalışır ve kurum
 * kuralı yeni hâlle yeniden denetlenir. Metin / sayı / evet-hayır alan olarak, iç içe değer JSON olarak. */
export function ActionEdit({
  args,
  disabled,
  onSubmit,
  onCancel,
}: {
  args: Record<string, unknown>
  disabled?: boolean
  onSubmit: (args: Record<string, unknown>) => void
  onCancel: () => void
}) {
  const { t } = useTranslation()
  const uid = useId()
  const entries = Object.entries(args)
  const form = useForm<ActionEditForm, unknown, Record<string, unknown>>({
    resolver: zodResolver(actionEditSchema(entries)),
    defaultValues: { values: entries.map(([, v]) => asText(v)) },
  })
  const values = useWatch({ control: form.control, name: "values" })
  const { errors } = form.formState
  const submit = form.handleSubmit((out) => onSubmit(out))
  return (
    <form className="flex flex-col gap-2" noValidate onSubmit={(e) => void submit(e)}>
      {entries.map(([key, original], i) => {
        const id = `${uid}-${i}`
        const long = typeof original === "object" || String(values[i] ?? "").length > 80
        const error = errors.values?.[i]?.message
        return (
          <div key={key} className="flex flex-col gap-1">
            <label htmlFor={id} className="font-mono text-label text-muted-foreground" translate="no">
              {key}
            </label>
            {long ? (
              <Textarea
                id={id}
                rows={3}
                className="font-mono text-label"
                aria-invalid={!!error}
                {...form.register(`values.${i}`)}
              />
            ) : (
              <Input id={id} aria-invalid={!!error} {...form.register(`values.${i}`)} />
            )}
            <InlineError className="text-label">{error}</InlineError>
          </div>
        )
      })}
      <div className="flex flex-wrap gap-2">
        <Button type="submit" size="sm" disabled={disabled}>
          {t("Düzenleyip onayla")}
        </Button>
        <Button type="button" size="sm" variant="ghost" disabled={disabled} onClick={onCancel}>
          {t("Geri")}
        </Button>
      </div>
    </form>
  )
}

/** Onay kartında "Not düş": işlem yapılmaz, not asistana araç sonucu olarak gider (asistan nota göre devam eder). */
export function ActionNote({
  disabled,
  onSubmit,
  onCancel,
}: {
  disabled?: boolean
  onSubmit: (message: string) => void
  onCancel: () => void
}) {
  const { t } = useTranslation()
  const id = useId()
  const [note, setNote] = useState("")
  return (
    <div className="flex flex-col gap-2">
      <label htmlFor={id} className="text-label font-medium">
        {t("Asistana not (işlem yapılmaz)")}
      </label>
      <Textarea id={id} rows={2} maxLength={500} value={note} onChange={(e) => setNote(e.target.value)} />
      <div className="flex flex-wrap gap-2">
        <Button size="sm" disabled={disabled || !note.trim()} onClick={() => onSubmit(note.trim())}>
          {t("Notu gönder")}
        </Button>
        <Button size="sm" variant="ghost" disabled={disabled} onClick={onCancel}>
          {t("Geri")}
        </Button>
      </div>
    </div>
  )
}
