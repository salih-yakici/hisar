/** Analitik ana sayfasında sesli görüşme kartı (SES S6b): dönemde görüşme varsa çağrı, hata oranı, kalite; tıklayınca
 * Analitik › Sesli görüşmeler (seçili asistanla). Görüşme yoksa görünmez. */
import { Link } from "@tanstack/react-router"
import { AudioLinesIcon, ChevronRightIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { formatNumber } from "@/lib/format"
import { formatSeconds, percent } from "../calls"
import { useCallStats } from "../hooks/use-calls"
import { rangeFor, type RangeKey } from "../range"

export function VoiceCallsCard({ range, assistant }: { range: RangeKey; assistant?: string }) {
  const { t } = useTranslation()
  const { start, end } = rangeFor(range)
  const stats = useCallStats(start, end, assistant)
  if (!stats.data || stats.data.calls === 0) return null
  const s = stats.data
  return (
    <Link
      to="/analytics/calls"
      search={{ range, ...(assistant ? { assistant } : {}) }}
      className="flex flex-wrap items-center gap-x-6 gap-y-2 rounded-xl border bg-card p-4 shadow-xs outline-none hover:bg-secondary/40 focus-visible:ring-3 focus-visible:ring-ring/50"
    >
      <span className="flex items-center gap-2 font-medium">
        <span className="flex size-8 items-center justify-center rounded-md bg-voice/10 text-voice">
          <AudioLinesIcon aria-hidden className="size-4" />
        </span>
        {t("Sesli görüşmeler")}
      </span>
      <span className="text-[13px] text-muted-foreground tabular-nums">
        {t("{{count}} çağrı", { count: s.calls })} · {t("ort. {{d}}", { d: formatSeconds(s.avg_duration_s, t) })} ·{" "}
        {t("hata {{p}}", { p: percent(s.error_rate) })}
        {s.avg_quality != null ? ` · ${t("kalite {{p}}", { p: percent(s.avg_quality) })}` : ""}
        {s.analyzed > 0 ? ` · ${t("{{n}} analiz", { n: formatNumber(s.analyzed) })}` : ""}
      </span>
      <ChevronRightIcon aria-hidden className="ml-auto size-4 text-muted-foreground" />
    </Link>
  )
}
