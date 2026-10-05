import { ActivityIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { cn } from "cn"

import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { SERVICE_LABEL } from "../activity-labels"
import { useServiceStatus } from "../hooks/use-overview"

/** Servis durumu (30 sn'de bir): yalnızca çalışıyor / sorun var; işleme kuyruğu sayısı. */
export function ServiceStatusCard() {
  const status = useServiceStatus()
  const { t } = useTranslation()
  const allOk = status.data?.every((s) => s.ok)
  return (
    <section aria-labelledby="durum-baslik" className="flex flex-col gap-4 rounded-xl border bg-card p-5 shadow-xs">
      <div className="flex items-center justify-between gap-3">
        <h2 id="durum-baslik" className="flex items-center gap-2 text-base font-semibold">
          <ActivityIcon aria-hidden className="size-4 text-muted-foreground" />
          {t("Servis durumu")}
        </h2>
        {status.isSuccess && (
          <span className={cn("text-xs font-medium", allOk ? "text-success" : "text-warning")} aria-live="polite">
            {allOk ? t("Tümü çalışıyor") : t("Sorun var")}
          </span>
        )}
      </div>
      {status.isPending ? (
        <LoadingSkeleton rows={3} />
      ) : status.isError ? (
        <p className="text-sm text-muted-foreground">{t("Durum bilgisi alınamadı.")}</p>
      ) : (
        <ul className="flex flex-col gap-2.5">
          {status.data.map((s) => (
            <li key={s.name} className="flex items-center gap-3 text-sm">
              <span className="relative flex size-2.5 shrink-0" aria-hidden>
                {s.ok && <span className="absolute inline-flex size-full animate-ping rounded-full bg-success/50" />}
                <span
                  className={cn("relative inline-flex size-2.5 rounded-full", s.ok ? "bg-success" : "bg-destructive")}
                />
              </span>
              <span className="flex-1">{SERVICE_LABEL[s.name] ? t(SERVICE_LABEL[s.name]) : s.name}</span>
              <span className="text-[13px] text-muted-foreground tabular-nums">
                {!s.ok
                  ? t("Yanıt vermiyor")
                  : s.queue != null
                    ? s.queue
                      ? t("{{count}} doküman sırada", { count: s.queue })
                      : t("Sıra boş")
                    : t("Çalışıyor")}
              </span>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}
