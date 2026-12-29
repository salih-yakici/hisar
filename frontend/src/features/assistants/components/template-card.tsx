import { ArrowRightIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { cn } from "cn"

import { BrowseCard } from "@/components/shared/browse/browse"
import { CategoryIcon } from "@/components/shared/category-icon"
import { TEMPLATE_CARD_SKILLS } from "../templates"
import type { Template } from "../types"
import { TemplateBadges, type SkillName } from "./template-preview"

/**
 * Şablon kartı (resimsiz, SGT): kategori simgesi, ad, kategori, rozet, 3 satır açıklama, en çok 4 yetenek çipi ("+N"),
 * altta hazırlık ipucu. Tıklayınca sağdan ayrıntı paneli açılır.
 */
export function TemplateCard({
  template: tpl,
  systems,
  skillName,
  onOpen,
}: {
  template: Template
  /** Önerilen bağlı sistemler (satıcı adları); boşsa "Bağlantı gerekmez" */
  systems: string[]
  skillName: SkillName
  onOpen: () => void
}) {
  const { t } = useTranslation()
  const skills = (tpl.definition.skills ?? []).map(skillName)
  const more = skills.length - TEMPLATE_CARD_SKILLS
  return (
    <BrowseCard onOpen={onOpen} className="min-h-56 gap-3 p-5">
      <span className="flex items-start gap-3">
        <CategoryIcon category={tpl.category} />
        <span className="flex min-w-0 flex-1 flex-col">
          <span className="text-card-title leading-snug font-semibold break-words">{tpl.name}</span>
          <span className="text-xs text-muted-foreground">{tpl.category}</span>
        </span>
        <span className="flex shrink-0 flex-wrap justify-end gap-1">
          <TemplateBadges template={tpl} />
        </span>
      </span>
      <span className="line-clamp-3 text-label text-muted-foreground">{tpl.description}</span>
      {skills.length > 0 && (
        <span className="flex flex-wrap gap-1.5">
          {skills.slice(0, TEMPLATE_CARD_SKILLS).map((s) => (
            <span key={s} className="rounded-full border px-2.5 py-px text-xs whitespace-nowrap">
              {s}
            </span>
          ))}
          {more > 0 && (
            <span className="rounded-full border px-2.5 py-px text-xs text-muted-foreground">
              {t("+{{count}}", { count: more })}
            </span>
          )}
        </span>
      )}
      <span className="mt-auto flex items-center gap-2 border-t pt-3 text-xs text-muted-foreground">
        <span
          aria-hidden
          className={cn("size-2 shrink-0 rounded-full", systems.length ? "bg-warning" : "bg-success")}
        />
        <span className="min-w-0">
          {systems.length ? t("Önerilen bağlantı: {{names}}", { names: systems.join(", ") }) : t("Bağlantı gerekmez")}
        </span>
        <span className="ml-auto inline-flex shrink-0 items-center gap-1 font-medium text-primary">
          {t("Ayrıntı")} <ArrowRightIcon aria-hidden className="size-3.5" />
        </span>
      </span>
    </BrowseCard>
  )
}
