/** Araç listesinin satırı: simge, ad ve tür, açıklama, durum, kaç asistanın kullandığı; tıklanınca ayrıntı paneli. */
import type { ReactNode } from "react"
import { ChevronRightIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { StatusBadge, type StatusTone } from "@/components/shared/status-badge"

export function ToolRow({
  mark,
  name,
  badges = [],
  description,
  state,
  users,
  onOpen,
}: {
  /** Simge ya da satıcı logosu */
  mark: ReactNode
  name: string
  badges?: { label: string; tone: StatusTone }[]
  description: string
  state: ReactNode
  /** Kullanan asistan sayısı; `null` = bilinmiyor */
  users: number | null
  onOpen: () => void
}) {
  const { t } = useTranslation()
  return (
    <li>
      <button
        type="button"
        aria-haspopup="dialog"
        onClick={onOpen}
        className="grid w-full grid-cols-[2.25rem_minmax(0,1fr)_1rem] items-center gap-x-3 gap-y-1 px-4 py-3 text-left transition-[background-color] duration-150 outline-none hover:bg-accent/40 focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:ring-inset md:grid-cols-[2.25rem_minmax(0,1fr)_11rem_7rem_1rem]"
      >
        <span className="flex size-9 items-center justify-center rounded-lg bg-primary/10 text-primary">{mark}</span>
        <span className="flex min-w-0 flex-col gap-0.5">
          <span className="flex flex-wrap items-center gap-x-2 gap-y-1">
            <span className="min-w-0 font-medium break-words">{name}</span>
            {badges.map((b) => (
              <StatusBadge key={b.label} tone={b.tone}>
                {b.label}
              </StatusBadge>
            ))}
          </span>
          <span className="truncate text-label text-muted-foreground">{description}</span>
        </span>
        <span className="col-start-2 row-start-2 md:col-start-3 md:row-start-1">{state}</span>
        <span className="col-start-2 row-start-3 text-label text-muted-foreground tabular-nums md:col-start-4 md:row-start-1">
          {users === null ? "" : users === 0 ? t("Kullanan yok") : t("{{count}} asistan", { count: users })}
        </span>
        <ChevronRightIcon aria-hidden className="col-start-3 row-start-1 size-4 text-muted-foreground md:col-start-5" />
      </button>
    </li>
  )
}
