/** Kurumun değiştirebildiği tek kısıt satırı (görev ayarları, kişi bütçesi): kurum sahibi platform aralığında yazar ya
 * da varsayılana döner, ötekiler yalnız görür. Metinler ve kaydetme kancaları kullanan özelliğin. */
import { useId, useState } from "react"
import { useTranslation } from "react-i18next"
import { cn } from "cn"
import { toast } from "sonner"

import { StatusBadge } from "@/components/shared/status-badge"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import type { components } from "@/lib/api-types.gen"
import { errorMessage } from "@/lib/errors"
import { formatNumber } from "@/lib/format"

/** Kısıt satırlarının ortak alanları; görev ayarları ve kişi bütçesi aynı biçimi döner. */
type Limit = Omit<components["schemas"]["TaskLimitOut"], "group">
interface Mutation<TVars> {
  isPending: boolean
  mutateAsync: (vars: TVars) => Promise<void>
}

export function LimitRow({
  row,
  label,
  hint,
  valueText = formatNumber(row.value),
  savedText = formatNumber,
  save,
  reset,
  className,
  inputClassName,
}: {
  row: Limit
  label: string
  hint?: string
  /** Salt okunur satırdaki değer */
  valueText?: string
  /** Kayıt bildirimindeki değer */
  savedText?: (value: number) => string
  save: Mutation<{ key: string; value: number }>
  reset: Mutation<string>
  className?: string
  inputClassName: string
}) {
  const { t } = useTranslation()
  const id = useId()
  const [draft, setDraft] = useState(String(row.value))
  // Sunucudan yeni değer gelince kutu onu gösterir
  const [served, setServed] = useState(row.value)
  if (served !== row.value) {
    setServed(row.value)
    setDraft(String(row.value))
  }
  const value = Number(draft)
  const valid =
    draft.trim() !== "" &&
    Number.isInteger(value) &&
    (row.min == null || value >= row.min) &&
    (row.max == null || value <= row.max)
  const busy = save.isPending || reset.isPending
  const submit = async () => {
    try {
      await save.mutateAsync({ key: row.key, value })
    } catch (e) {
      toast.error(errorMessage(e))
      return
    }
    toast.success(t("“{{label}}” {{value}} oldu.", { label, value: savedText(value) }))
  }
  const back = async () => {
    try {
      await reset.mutateAsync(row.key)
    } catch (e) {
      toast.error(errorMessage(e))
      return
    }
    setDraft(String(row.default))
    toast.success(t("“{{label}}” varsayılana döndü.", { label }))
  }
  return (
    <li className={cn("flex flex-wrap items-center justify-between gap-x-4 gap-y-2 py-2", className)}>
      <div className="flex min-w-0 flex-col gap-0.5">
        <label htmlFor={row.editable ? id : undefined} className="flex flex-wrap items-center gap-2 text-sm">
          {label}
          {row.set_by === "tenant" && <StatusBadge tone="warning">{t("Kurum değiştirdi")}</StatusBadge>}
          {row.set_by === "operator" && <StatusBadge tone="neutral">{t("Operatör ayarladı")}</StatusBadge>}
        </label>
        {hint && (
          <span id={`${id}-hint`} className="text-label text-muted-foreground tabular-nums">
            {hint}
          </span>
        )}
      </div>
      {row.editable ? (
        <div className="flex flex-wrap items-center gap-2">
          <Input
            id={id}
            type="number"
            inputMode="numeric"
            min={row.min ?? 0}
            max={row.max ?? undefined}
            aria-describedby={`${id}-hint`}
            aria-invalid={!valid}
            className={cn("tabular-nums", inputClassName)}
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
          />
          <Button size="sm" disabled={busy || !valid || value === row.value} onClick={() => void submit()}>
            {t("Kaydet")}
          </Button>
          {row.set_by === "tenant" && (
            <Button size="sm" variant="ghost" disabled={busy} onClick={() => void back()}>
              {t("Varsayılana dön")}
            </Button>
          )}
        </div>
      ) : (
        <span className="text-sm font-medium tabular-nums">{valueText}</span>
      )}
    </li>
  )
}
