/** Analitik bölümleri (yeniden tasarım): Genel · Sesli görüşmeler · Koşular; dönem ve görünüm (asistan) bölümler
 * arasında korunur. */
import { Link } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"
import { cn } from "cn"

import type { RangeKey } from "../range"

const ITEM = "rounded-md px-3.5 py-1.5 text-[13px] outline-none focus-visible:ring-3 focus-visible:ring-ring/50"

export function AnalyticsNav({
  current,
  range,
  assistant,
}: {
  current: "overview" | "calls" | "runs"
  range: RangeKey
  assistant?: string
}) {
  const { t } = useTranslation()
  const search = { range, ...(assistant ? { assistant } : {}) }
  return (
    <nav aria-label={t("Analitik bölümleri")} className="flex gap-1 rounded-lg bg-muted p-1">
      <Link
        to="/analytics"
        search={search}
        aria-current={current === "overview" ? "page" : undefined}
        className={cn(
          ITEM,
          current === "overview" ? "bg-card font-semibold shadow-xs" : "text-muted-foreground hover:text-foreground"
        )}
      >
        {t("Genel")}
      </Link>
      <Link
        to="/analytics/calls"
        search={search}
        aria-current={current === "calls" ? "page" : undefined}
        className={cn(
          ITEM,
          current === "calls"
            ? "border-b-2 border-voice bg-card font-semibold shadow-xs"
            : "text-muted-foreground hover:text-foreground"
        )}
      >
        {t("Sesli görüşmeler")}
      </Link>
      <Link
        to="/analytics/runs"
        search={search}
        aria-current={current === "runs" ? "page" : undefined}
        className={cn(
          ITEM,
          current === "runs" ? "bg-card font-semibold shadow-xs" : "text-muted-foreground hover:text-foreground"
        )}
      >
        {t("Koşular")}
      </Link>
    </nav>
  )
}
