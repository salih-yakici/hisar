import { Link } from "@tanstack/react-router"
import { HistoryIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { formatDateTime } from "@/lib/format"
import { ACTIVITY } from "../activity-labels"
import { useActivity } from "../hooks/use-overview"

export function RecentActivity() {
  const activity = useActivity(true)
  const { t } = useTranslation()
  return (
    <section aria-labelledby="etkinlik-baslik" className="flex flex-col gap-4 rounded-xl border bg-card p-5 shadow-xs">
      <h2 id="etkinlik-baslik" className="flex items-center gap-2 text-base font-semibold">
        <HistoryIcon aria-hidden className="size-4 text-muted-foreground" />
        {t("Son etkinlikler")}
      </h2>
      {activity.isPending ? (
        <LoadingSkeleton rows={4} />
      ) : activity.isError ? (
        <p className="text-sm text-muted-foreground">{t("Etkinlikler alınamadı.")}</p>
      ) : activity.data.filter((a) => ACTIVITY[a.action]).length === 0 ? (
        <p className="text-sm text-muted-foreground">
          {t("Henüz etkinlik yok. İlk koleksiyonunu ya da asistanını oluştur.")}
        </p>
      ) : (
        <ol className="flex flex-col">
          {/* Bilinmeyen eylem ham kodla gösterilmez */}
          {activity.data
            .filter((a) => ACTIVITY[a.action])
            .map((a, i) => {
              const label = ACTIVITY[a.action]
              return (
                <li key={i} className="flex items-center gap-3 border-b py-2.5 text-sm last:border-b-0">
                  <span className="size-1.5 shrink-0 rounded-full bg-primary" aria-hidden />
                  {label.to ? (
                    <Link to={label.to} className="flex-1 underline-offset-4 hover:underline">
                      {t(label.text)}
                    </Link>
                  ) : (
                    <span className="flex-1">{t(label.text)}</span>
                  )}
                  <time dateTime={a.at} className="text-[13px] text-muted-foreground tabular-nums">
                    {formatDateTime(a.at)}
                  </time>
                </li>
              )
            })}
        </ol>
      )}
    </section>
  )
}
