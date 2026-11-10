/** Detay başlığı (yeniden tasarım, seviye 2–3): nereden gelindiğini gösteren yol satırı, başlık cümlesi, alt bilgi ve
 * kaldırılabilir süzgeç çipleri. */
import type { ReactNode } from "react"
import { XIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

export type Crumb = { label: string; onSelect?: () => void }
export type FilterChip = { key: string; label: string; onRemove?: () => void }

export function DrillHeader({
  crumbs,
  title,
  subtitle,
  chips = [],
  actions,
}: {
  crumbs: Crumb[]
  title: string
  subtitle?: ReactNode
  chips?: FilterChip[]
  actions?: ReactNode
}) {
  const { t } = useTranslation()
  return (
    <header className="flex flex-col gap-2">
      <nav aria-label={t("Konum")}>
        <ol className="flex flex-wrap items-center gap-1.5 text-[13px] text-muted-foreground">
          {crumbs.map((c, i) => (
            <li key={`${c.label}-${i}`} className="flex items-center gap-1.5">
              {i > 0 && <span aria-hidden>›</span>}
              {c.onSelect ? (
                <button
                  type="button"
                  onClick={c.onSelect}
                  className="rounded-sm text-primary outline-none hover:underline focus-visible:ring-3 focus-visible:ring-ring/50"
                >
                  {c.label}
                </button>
              ) : (
                <span aria-current="page" className="font-semibold text-foreground">
                  {c.label}
                </span>
              )}
            </li>
          ))}
        </ol>
      </nav>
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div className="flex min-w-0 flex-col gap-1">
          <h1 className="text-2xl font-semibold tracking-tight">{title}</h1>
          {subtitle && <p className="text-muted-foreground">{subtitle}</p>}
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {chips.map((c) => (
            <span
              key={c.key}
              className="inline-flex h-8 items-center gap-1.5 rounded-full border border-warning/40 bg-warning/10 pr-1 pl-3 text-[13px]"
            >
              {c.label}
              {c.onRemove && (
                <button
                  type="button"
                  onClick={c.onRemove}
                  aria-label={t("Süzgeci kaldır: {{label}}", { label: c.label })}
                  className="flex size-6 items-center justify-center rounded-full outline-none hover:bg-warning/20 focus-visible:ring-3 focus-visible:ring-ring/50"
                >
                  <XIcon aria-hidden className="size-3.5" />
                </button>
              )}
            </span>
          ))}
          {actions}
        </div>
      </div>
    </header>
  )
}
