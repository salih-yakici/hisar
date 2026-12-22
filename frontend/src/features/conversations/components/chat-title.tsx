/** Sohbet ekranının başlık satırındaki konum (KPA maketi): açık sohbetin başlığı; projede "Projeler › proje" ve
 * "proje › sohbet". Öncekiler bağlantı, sonuncusu düz metin. */
import { Fragment } from "react"
import { useTranslation } from "react-i18next"

export interface Crumb {
  label: string
  onClick?: () => void
}

export function ChatTitle({ crumbs }: { crumbs: Crumb[] }) {
  const { t } = useTranslation()
  const last = crumbs[crumbs.length - 1]
  if (crumbs.length === 1) return <p className="min-w-0 flex-1 truncate text-card-title font-semibold">{last.label}</p>
  return (
    <nav aria-label={t("Konum")} className="flex min-w-0 flex-1 items-center gap-1.5 text-card-title">
      {crumbs.slice(0, -1).map((c) => (
        <Fragment key={c.label}>
          <button
            type="button"
            onClick={c.onClick}
            className="min-h-11 max-w-[40%] shrink-0 truncate rounded-sm text-muted-foreground outline-none hover:text-foreground focus-visible:ring-3 focus-visible:ring-ring/50 md:min-h-8"
          >
            {c.label}
          </button>
          <span aria-hidden className="text-muted-foreground">
            ›
          </span>
        </Fragment>
      ))}
      <span aria-current="page" className="min-w-0 truncate font-semibold">
        {last.label}
      </span>
    </nav>
  )
}
