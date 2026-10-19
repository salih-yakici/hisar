import { useId, useState } from "react"
import { useTranslation } from "react-i18next"

import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Textarea } from "@/components/ui/textarea"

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
  const [values, setValues] = useState<Record<string, string>>(() =>
    Object.fromEntries(
      Object.entries(args).map(([k, v]) => [k, typeof v === "string" ? v : JSON.stringify(v, null, 2)])
    )
  )
  const [error, setError] = useState<string | null>(null)
  const submit = () => {
    const out: Record<string, unknown> = {}
    for (const [key, original] of Object.entries(args)) {
      const raw = values[key] ?? ""
      if (typeof original === "string") out[key] = raw
      else {
        try {
          out[key] = JSON.parse(raw)
        } catch {
          setError(t("“{{field}}” geçerli bir değer değil (sayı, true / false ya da JSON).", { field: key }))
          return
        }
      }
    }
    setError(null)
    onSubmit(out)
  }
  return (
    <div className="flex flex-col gap-2">
      {Object.entries(args).map(([key, original]) => {
        const id = `${uid}-${key}`
        const long = typeof original === "object" || String(values[key] ?? "").length > 80
        return (
          <div key={key} className="flex flex-col gap-1">
            <label htmlFor={id} className="font-mono text-[13px] text-muted-foreground" translate="no">
              {key}
            </label>
            {long ? (
              <Textarea
                id={id}
                rows={3}
                className="font-mono text-[13px]"
                value={values[key] ?? ""}
                onChange={(e) => setValues((v) => ({ ...v, [key]: e.target.value }))}
              />
            ) : (
              <Input
                id={id}
                value={values[key] ?? ""}
                onChange={(e) => setValues((v) => ({ ...v, [key]: e.target.value }))}
              />
            )}
          </div>
        )
      })}
      {error && (
        <p role="alert" className="text-[13px] text-destructive">
          {error}
        </p>
      )}
      <div className="flex flex-wrap gap-2">
        <Button size="sm" disabled={disabled} onClick={submit}>
          {t("Düzenleyip onayla")}
        </Button>
        <Button size="sm" variant="ghost" disabled={disabled} onClick={onCancel}>
          {t("Geri")}
        </Button>
      </div>
    </div>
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
      <label htmlFor={id} className="text-[13px] font-medium">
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
