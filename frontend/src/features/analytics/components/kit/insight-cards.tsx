/** "Bu dönem ne oldu?" (yeniden tasarım, seviye 1): veriden kurala dayalı en çok üç bulgu; her biri ilgili detaya
 * gider. Bulgu yoksa görünmez. */
import { ArrowRightIcon, CircleAlertIcon, LightbulbIcon, TrendingDownIcon, TrendingUpIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { cn } from "cn"

export type Insight = {
  id: string
  tone: "up" | "down" | "warn" | "info"
  title: string
  text: string
  action?: { label: string; onSelect: () => void }
}

const TONES = {
  up: { icon: TrendingUpIcon, box: "bg-success/10 text-success" },
  down: { icon: TrendingDownIcon, box: "bg-destructive/10 text-destructive" },
  warn: { icon: CircleAlertIcon, box: "bg-warning/12 text-warning" },
  info: { icon: LightbulbIcon, box: "bg-accent text-accent-foreground" },
} as const

export function InsightCards({ items, title }: { items: Insight[]; title?: string }) {
  const { t } = useTranslation()
  if (items.length === 0) return null
  return (
    <section aria-labelledby="insights-title" className="flex flex-col gap-3">
      <h2 id="insights-title" className="text-card-title font-semibold">
        {title ?? t("Bu dönem ne oldu?")}
      </h2>
      <ul className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {items.slice(0, 3).map((i) => {
          const tone = TONES[i.tone]
          const body = (
            <>
              <span className={cn("flex size-8 shrink-0 items-center justify-center rounded-lg", tone.box)}>
                <tone.icon aria-hidden className="size-4" />
              </span>
              <span className="flex min-w-0 flex-col gap-1 text-left">
                <span className="font-semibold">{i.title}</span>
                <span className="text-label text-muted-foreground">{i.text}</span>
                {i.action && (
                  <span className="flex items-center gap-1 text-xs font-semibold text-primary">
                    {i.action.label} <ArrowRightIcon aria-hidden className="size-3" />
                  </span>
                )}
              </span>
            </>
          )
          return (
            <li key={i.id} className="flex">
              {i.action ? (
                <button
                  type="button"
                  onClick={i.action.onSelect}
                  className="flex flex-1 gap-3 rounded-xl border bg-card p-4 shadow-xs transition-[box-shadow,translate] outline-none hover:-translate-y-0.5 hover:shadow-md focus-visible:ring-3 focus-visible:ring-ring/50"
                >
                  {body}
                </button>
              ) : (
                <div className="flex flex-1 gap-3 rounded-xl border bg-card p-4 shadow-xs">{body}</div>
              )}
            </li>
          )
        })}
      </ul>
    </section>
  )
}
