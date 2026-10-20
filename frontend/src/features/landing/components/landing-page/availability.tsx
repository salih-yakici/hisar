import { cn } from "cn"
import { useTranslation } from "react-i18next"

import type { Availability } from "./content"

/** Yol haritasındaki ("Yakında") ya da talep üzerine sunulan servis rozeti; ikisi de yoksa hiçbir şey. */
export function AvailabilityBadge({ soon, onRequest, className }: Availability & { className?: string }) {
  const { t } = useTranslation()
  if (!soon && !onRequest) return null
  return (
    <span
      className={cn(
        "inline-flex h-5 shrink-0 items-center rounded-full border px-2 text-[11px] font-medium whitespace-nowrap",
        soon ? "border-primary/30 bg-primary/10 text-primary" : "border-border bg-secondary text-muted-foreground",
        className
      )}
    >
      {soon ? t("Yakında") : t("Talep üzerine")}
    </span>
  )
}
