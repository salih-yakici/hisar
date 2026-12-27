/** Tüm projeler kartları (PPY maketi): kendi projen (kimler görüyor, sohbet sayın) ve başkasınınki (yetkin, sahibi). */
import type { ReactNode } from "react"
import { BuildingIcon, FolderIcon, LockIcon, UsersIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { Badge } from "@/components/ui/badge"
import { formatDate, formatNumber } from "@/lib/format"
import type { Project, ProjectCard } from "../api"
import { ACCESS_RIGHTS, sharedCounts } from "../project-access"

/** Maketteki mavi rozet: paylaşılmış proje */
const SHARED_BADGE = "bg-primary/10 text-primary"

export function ProjectCardGrid({ children }: { children: ReactNode }) {
  return <ul className="grid grid-cols-[repeat(auto-fill,minmax(min(18rem,100%),1fr))] gap-4">{children}</ul>
}

function CardFrame({
  name,
  summary,
  badge,
  footer,
  onOpen,
}: {
  name: string
  summary: string
  badge: ReactNode
  footer: string
  onOpen: () => void
}) {
  const { t } = useTranslation()
  return (
    <li className="flex min-w-0">
      <button
        type="button"
        onClick={onOpen}
        className="flex min-h-40 w-full min-w-0 flex-col gap-2 rounded-xl border bg-card p-4 text-left shadow-xs outline-none hover:bg-accent/40 focus-visible:ring-3 focus-visible:ring-ring/50"
      >
        <span className="flex w-full items-center gap-2">
          <FolderIcon aria-hidden className="size-4 shrink-0 text-primary" />
          <span className="min-w-0 truncate text-card-title font-semibold">{name}</span>
        </span>
        <span className="line-clamp-2 max-w-full text-label break-words text-muted-foreground">
          {summary || t("Talimat yok")}
        </span>
        <span className="mt-auto flex max-w-full flex-wrap items-center gap-2">{badge}</span>
        <span className="max-w-full truncate text-xs text-muted-foreground">{footer}</span>
      </button>
    </li>
  )
}

/** Kendi projen; `inOrg`: "Kuruma açık" sekmesinde, sahibi yerine "Senin projen". */
export function OwnProjectCard({
  project: p,
  inOrg = false,
  onOpen,
}: {
  project: Project
  inOrg?: boolean
  onOpen: () => void
}) {
  const { t } = useTranslation()
  const counts = p.sharing ? sharedCounts(t, p.sharing) : null
  const date = formatDate(p.updated_at)
  return (
    <CardFrame
      name={p.name}
      summary={p.instructions.split("\n")[0]}
      onOpen={onOpen}
      badge={
        inOrg ? (
          <Badge variant="secondary">{t("Senin projen")}</Badge>
        ) : p.sharing?.everyone ? (
          <Badge className={SHARED_BADGE}>
            <BuildingIcon aria-hidden /> {t("Kuruma açık")}
          </Badge>
        ) : counts ? (
          <Badge className={SHARED_BADGE}>
            <UsersIcon aria-hidden /> {counts}
          </Badge>
        ) : (
          <Badge variant="secondary">
            <LockIcon aria-hidden /> {t("Yalnızca sen")}
          </Badge>
        )
      }
      footer={
        p.conversation_count
          ? t("{{n}} sohbetin · {{date}}", { n: formatNumber(p.conversation_count), date })
          : t("Sohbetin yok · {{date}}", { date })
      }
    />
  )
}

/** Başkasının projesi: sohbet sayısı yok (kimin kaç sohbeti olduğu gösterilmez). */
export function SharedProjectCard({ project: p, onOpen }: { project: ProjectCard; onOpen: () => void }) {
  const { t } = useTranslation()
  const { badge } = ACCESS_RIGHTS[p.access]
  return (
    <CardFrame
      name={p.name}
      summary={p.summary}
      onOpen={onOpen}
      badge={
        <>
          {badge && <Badge variant="secondary">{t(badge)}</Badge>}
          {p.owner_email && (
            <span className="min-w-0 truncate text-xs text-muted-foreground" title={p.owner_email}>
              {t("Sahibi: {{name}}", { name: p.owner_email.split("@")[0] })}
            </span>
          )}
        </>
      }
      footer={formatDate(p.updated_at)}
    />
  )
}
