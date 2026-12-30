/** Kişi başına aylık bütçe (KK): kurum sahibi platform aralığında değiştirir; yönetici görür. 0 = sınırsız. */
import { useTranslation } from "react-i18next"

import { LimitRow } from "@/components/shared/limit-row"
import { k } from "@/lib/i18n"
import { useResetUsageLimit, useUpdateUsageLimit, useUsageLimits } from "../hooks/use-user-usage"
import type { UsageLimit } from "../types"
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
  const save = useUpdateUsageLimit()
  const reset = useResetUsageLimit()
  const text = lookup(LABELS, row.key)
  return (
    <LimitRow
      row={row}
      label={text ? t(text.label) : row.key}
      hint={text && t(text.hint)}
      valueText={row.key === "user_monthly_tokens" && row.value === 0 ? t("Sınırsız") : undefined}
      save={save}
      reset={reset}
      className="py-2.5"
      inputClassName="w-32"
    />
  )
}
