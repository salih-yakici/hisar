/** Kişi başına aylık bütçe (KK): kurum sahibi platform aralığında değiştirir; yönetici görür. 0 = sınırsız. */
import { useId, useState } from "react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { StatusBadge } from "@/components/shared/status-badge"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { errorMessage } from "@/lib/errors"
import { k } from "@/lib/i18n"
import { useResetUsageLimit, useUpdateUsageLimit, useUsageLimits } from "../hooks/use-user-usage"
import type { UsageLimit } from "../types"
import { formatNumber } from "@/lib/format"
import { lookup } from "@/lib/lookup"

const LABELS = {
  user_monthly_tokens: {
    label: k("Kişi başına aylık token"),
    hint: k("Dolunca kişi yeni soru soramaz; onay bekleyen işi tamamlanır. 0 = sınırsız."),
  },
  user_budget_warn_pct: {
    label: k("Uyarı eşiği (%)"),
    hint: k("Kişi bu orana gelince sohbette uyarı görür."),
  },
} as const

export function UserBudget() {
  const { t } = useTranslation()
  const limits = useUsageLimits()
  if (!limits.data) return null
  return (
    <ul className="flex flex-col divide-y rounded-lg border bg-muted/20 px-3" aria-label={t("Kişi başına bütçe")}>
      {limits.data.map((r) => (
        <BudgetRow key={`${r.key}-${r.value}`} row={r} />
      ))}
    </ul>
  )
}

function BudgetRow({ row }: { row: UsageLimit }) {
  const { t } = useTranslation()
  const id = useId()
  const save = useUpdateUsageLimit()
  const reset = useResetUsageLimit()
  const [draft, setDraft] = useState(String(row.value))
  const value = Number(draft)
  const valid =
    draft.trim() !== "" &&
    Number.isInteger(value) &&
    (row.min == null || value >= row.min) &&
    (row.max == null || value <= row.max)
  const busy = save.isPending || reset.isPending
  const text = lookup(LABELS, row.key)
  const label = text ? t(text.label) : row.key
  const run = async (fn: () => Promise<void>, done: string) => {
    try {
      await fn()
    } catch (e) {
      toast.error(errorMessage(e))
      return
    }
    toast.success(done)
  }
  return (
    <li className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 py-2.5">
      <div className="flex min-w-0 flex-col gap-0.5">
        <label htmlFor={row.editable ? id : undefined} className="flex flex-wrap items-center gap-2 text-sm">
          {label}
          {row.set_by === "tenant" && <StatusBadge tone="warning">{t("Kurum değiştirdi")}</StatusBadge>}
          {row.set_by === "operator" && <StatusBadge tone="neutral">{t("Operatör ayarladı")}</StatusBadge>}
        </label>
        {text && (
          <span id={`${id}-hint`} className="text-label text-muted-foreground">
            {t(text.hint)}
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
            className="w-32 tabular-nums"
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
          />
          <Button
            size="sm"
            disabled={busy || !valid || value === row.value}
            onClick={() =>
              void run(
                () => save.mutateAsync({ key: row.key, value }),
                t("“{{label}}” {{value}} oldu.", { label, value: formatNumber(value) })
              )
            }
          >
            {t("Kaydet")}
          </Button>
          {row.set_by === "tenant" && (
            <Button
              size="sm"
              variant="ghost"
              disabled={busy}
              onClick={() => void run(() => reset.mutateAsync(row.key), t("“{{label}}” varsayılana döndü.", { label }))}
            >
              {t("Varsayılana dön")}
            </Button>
          )}
        </div>
      ) : (
        <span className="text-sm font-medium tabular-nums">
          {row.key === "user_monthly_tokens" && row.value === 0 ? t("Sınırsız") : formatNumber(row.value)}
        </span>
      )}
    </li>
  )
}
