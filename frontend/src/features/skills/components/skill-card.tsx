import { Link } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"
import { cn } from "cn"

import { STRETCHED_LINK } from "@/components/shared/visual-card"
import { Button } from "@/components/ui/button"
import type { SkillItem } from "../skill-item"
import { KIND_LABEL } from "./kind-badge"
import { PublishBadge } from "./publish-badge"
import { SkillIcon } from "./skill-icon"

/** Skill kartı: başlık düğmesi kartı kaplar ve önizlemeyi açar; kurum skill'inde "Düzenle" onun üstünde ayrı bağlantı. */
export function SkillCard({ skill, onOpen }: { skill: SkillItem; onOpen: () => void }) {
  const { t } = useTranslation()
  const kind = KIND_LABEL[skill.kind]
  return (
    <article className="relative flex w-full min-w-0 flex-col gap-3 rounded-xl border bg-card p-4 shadow-xs transition-[background-color,border-color] duration-150 hover:border-primary/40 hover:bg-accent/30">
      <div className="flex items-center gap-3">
        <SkillIcon category={skill.category} />
        <div className="min-w-0">
          <h3 className="text-card-title leading-snug font-semibold break-words">
            {/* Düğme kartı kaplar (erişilebilir adı skill adı); görünen ad ekran okuyucuda bir kez okunur */}
            <span aria-hidden>{skill.name}</span>
            <button
              type="button"
              aria-haspopup="dialog"
              onClick={onOpen}
              className={cn(STRETCHED_LINK, "cursor-pointer focus-visible:ring-3 focus-visible:ring-ring/50")}
            >
              <span className="sr-only">{skill.name}</span>
            </button>
          </h3>
          <p className="text-xs break-words text-muted-foreground">
            {/* Katalog kategorisi Türkçe gelir: türle aynıysa (Biçim) bir kez yazılır */}
            {skill.category && skill.category !== kind ? `${skill.category} · ${t(kind)}` : t(kind)}
          </p>
        </div>
      </div>
      <p className="line-clamp-2 text-label text-muted-foreground">{skill.description}</p>
      {(skill.tenant || skill.files.length > 0) && (
        <div className="mt-auto flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
          {skill.tenant && <PublishBadge skill={skill.tenant} />}
          {skill.files.length > 0 && <span>{t("{{count}} dosya", { count: skill.files.length })}</span>}
          {skill.tenant && (
            <Button asChild variant="outline" size="sm" className="relative z-10 ml-auto">
              <Link
                to="/skills/$slug"
                params={{ slug: skill.slug }}
                aria-label={t("{{name}}: düzenle", { name: skill.name })}
              >
                {t("Düzenle")}
              </Link>
            </Button>
          )}
        </div>
      )}
    </article>
  )
}
