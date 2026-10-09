import { useTranslation } from "react-i18next"
import { cn } from "cn"

import { dateFormat } from "@/lib/format"
import { k } from "@/lib/i18n"
import { daysBetween } from "@/lib/series"
import { healthState, type HealthState } from "../health"
import type { AssistantHealthReport } from "../types"

type HealthDay = AssistantHealthReport["daily"][number]

const DAY_MIN_RUNS = 3 // günlük hücrede bundan az çağrıda oran gürültü: yalnızca "çalıştı"

export const STATE_STYLE: Record<HealthState, { label: string; className: string }> = {
  idle: { label: k("Çağrı yok"), className: "bg-muted" },
  ok: { label: k("Sorunsuz"), className: "bg-success/70" },
  not_found: { label: k("Çok bulamadım"), className: "bg-warning/80" },
  errors: { label: k("Hata yüksek"), className: "bg-destructive/80" },
}

/**
 * Asistan sağlığı ısı haritası (Analitik): satır asistan, sütun gün. Hücre durumu çağrı / hata / bulamadım
 * oranından; üstüne gelince sayılar. Ayrıntılı sayılar altındaki tabloda. Satıra tıklanınca asistan görünümü.
 */
export function HealthHeatmap({
  start,
  end,
  rows,
  daily,
  onSelect,
}: {
  start: string
  end: string
  rows: { slug: string; name: string }[]
  daily: HealthDay[]
  onSelect?: (slug: string) => void
}) {
  const { t } = useTranslation()
  const days = daysBetween(start, end)
  const short = dateFormat({ day: "numeric", month: "short" })
  const cell = new Map(daily.map((d) => [`${d.slug}|${d.day}`, d]))
  const size = days.length > 45 ? "size-2.5" : "size-3.5"
  if (rows.length === 0) {
    return <p className="text-sm text-muted-foreground">{t("Bu dönemde asistan çağrısı yok.")}</p>
  }
  return (
    <div className="flex flex-col gap-3">
      <div className="relative max-w-full overflow-x-auto">
        <table className="border-separate border-spacing-[3px]" aria-label={t("Asistan sağlığı, günlere göre")}>
          <thead>
            <tr>
              <th scope="col" className="sr-only">
                {t("Asistan")}
              </th>
              {days.map((d, i) => (
                <th key={d} scope="col" className="p-0 text-[10px] font-normal text-muted-foreground">
                  {i % 7 === 0 ? (
                    <span className="block w-0 overflow-visible whitespace-nowrap">
                      {short.format(new Date(`${d}T00:00:00`))}
                    </span>
                  ) : (
                    <span className="sr-only">{d}</span>
                  )}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.slug}>
                <th scope="row" className="max-w-40 pr-2 text-left text-[13px] font-medium whitespace-nowrap">
                  {onSelect ? (
                    <button
                      type="button"
                      onClick={() => onSelect(r.slug)}
                      className="max-w-40 truncate rounded-sm text-left outline-none hover:underline focus-visible:ring-3 focus-visible:ring-ring/50"
                    >
                      {r.name}
                    </button>
                  ) : (
                    <span className="block max-w-40 truncate">{r.name}</span>
                  )}
                </th>
                {days.map((d) => {
                  const c = cell.get(`${r.slug}|${d}`)
                  const state = healthState(c?.runs ?? 0, c?.errors ?? 0, c?.not_found ?? 0, DAY_MIN_RUNS)
                  const label = c
                    ? t("{{day}}: {{runs}} çağrı, {{errors}} hata, {{nf}} bulamadım", {
                        day: short.format(new Date(`${d}T00:00:00`)),
                        runs: c.runs,
                        errors: c.errors,
                        nf: c.not_found,
                      })
                    : t("{{day}}: çağrı yok", { day: short.format(new Date(`${d}T00:00:00`)) })
                  return (
                    <td key={d} className="p-0">
                      <span title={label} className={cn("block rounded-[3px]", size, STATE_STYLE[state].className)}>
                        <span className="sr-only">{label}</span>
                      </span>
                    </td>
                  )
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <ul className="flex flex-wrap gap-4 text-xs text-muted-foreground" aria-label={t("Lejant")}>
        {(Object.keys(STATE_STYLE) as HealthState[]).map((s) => (
          <li key={s} className="flex items-center gap-1.5">
            <span aria-hidden className={cn("size-3 rounded-[3px]", STATE_STYLE[s].className)} />
            {t(STATE_STYLE[s].label)}
          </li>
        ))}
      </ul>
    </div>
  )
}
