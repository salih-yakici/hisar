import { useTranslation } from "react-i18next"

import { Skeleton } from "@/components/ui/skeleton"

/** DNA › Hareket: iskelet yükleyici (nabız), spinner yok. Ekran okuyucuya durum bildirilir. */
export function LoadingSkeleton({ rows = 4 }: { rows?: number }) {
  const { t } = useTranslation()
  return (
    <div role="status" aria-live="polite" className="flex flex-col gap-3">
      <span className="sr-only">{t("Yükleniyor…")}</span>
      {Array.from({ length: rows }, (_, i) => (
        <Skeleton key={i} className="h-11 w-full rounded-md" />
      ))}
    </div>
  )
}
