/** Kişinin aylık token sınırı (KK): eşiğe gelince uyarı, dolunca "yeni ay başında açılır". Sınır yoksa görünmez. */
import { TriangleAlertIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { cn } from "cn"

import { useMyUsage } from "@/lib/chat/hooks"
import { numberFormat } from "@/lib/format"

export function BudgetNotice({ pending }: { pending: boolean }) {
  const { t } = useTranslation()
  const usage = useMyUsage(pending)
  if (!usage || usage.monthly_tokens <= 0) return null
  const share = usage.month_tokens / usage.monthly_tokens
  if (share * 100 < usage.warn_pct) return null
  const full = share >= 1
  return (
    <p
      role="status"
      className={cn(
        "flex items-start gap-1.5 rounded-md px-2.5 py-1.5 text-[13px]",
        full ? "bg-destructive/10 text-destructive" : "bg-warning/10 text-warning"
      )}
    >
      <TriangleAlertIcon aria-hidden className="mt-0.5 size-3.5 shrink-0" />
      {full
        ? t("Bu ayki kullanım sınırın doldu. Yeni ay başında açılır; acilse kurum yöneticine yaz.")
        : t("Bu ayki kullanım sınırının {{pct}} kadarını kullandın.", {
            pct: numberFormat({ style: "percent", maximumFractionDigits: 0 }).format(share),
          })}
    </p>
  )
}
