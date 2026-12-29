import { FileTextIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { BrowseCard } from "@/components/shared/browse/browse"
import { StatusBadge } from "@/components/shared/status-badge"
import type { SkillItem } from "../skill-item"
import { KindBadge } from "./kind-badge"
import { PublishBadge } from "./publish-badge"

export function SkillCard({ skill, onOpen }: { skill: SkillItem; onOpen: () => void }) {
  const { t } = useTranslation()
  return (
    <BrowseCard onOpen={onOpen}>
      <span className="flex flex-wrap items-center gap-1.5">
        <span className="min-w-0 flex-1 truncate font-medium">{skill.name}</span>
        <KindBadge kind={skill.kind} />
      </span>
      <span className="line-clamp-2 text-label text-muted-foreground">{skill.description}</span>
      <span className="mt-auto flex flex-wrap items-center gap-1.5 pt-1 text-xs text-muted-foreground">
        <StatusBadge tone="neutral">{skill.source === "platform" ? t("Platform") : t("Kurumun")}</StatusBadge>
        {skill.category && <span>{skill.category}</span>}
        {skill.files.length > 0 && (
          <span className="flex items-center gap-1">
            <FileTextIcon aria-hidden className="size-3.5" />
            {t("{{count}} dosya", { count: skill.files.length })}
          </span>
        )}
        {skill.tenant && <PublishBadge skill={skill.tenant} />}
      </span>
    </BrowseCard>
  )
}
