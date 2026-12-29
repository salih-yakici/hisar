import { Link } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"

import { RichText } from "@/components/shared/chat/answer-parts"
import { SidePanel, SidePanelDescription, SidePanelHeader, SidePanelTitle } from "@/components/shared/side-panel"
import { StatusBadge } from "@/components/shared/status-badge"
import { Button } from "@/components/ui/button"
import { formatDateTime } from "@/lib/format"
import type { SkillItem } from "../skill-item"
import { KindBadge } from "./kind-badge"
import { PublishBadge } from "./publish-badge"
import { SkillIcon } from "./skill-icon"

/** Skill önizlemesi (sağdan çekmece): yönerge, dosyalar, önerilen bağlantılar; kurum skill'inde "Düzenle". */
export function SkillPreview({ skill, onClose }: { skill: SkillItem | null; onClose: () => void }) {
  const { t } = useTranslation()
  return (
    <SidePanel
      plain
      open={skill !== null}
      onOpenChange={(o) => !o && onClose()}
      className="overflow-y-auto data-[side=right]:w-full data-[side=right]:sm:max-w-xl"
    >
      {skill && (
        <>
          <SidePanelHeader className="flex-row items-start gap-3 pr-12">
            <SkillIcon category={skill.category} />
            <div className="flex min-w-0 flex-1 flex-col gap-1">
              <SidePanelTitle className="text-lg leading-snug font-semibold break-words">{skill.name}</SidePanelTitle>
              <SidePanelDescription>{skill.description}</SidePanelDescription>
            </div>
          </SidePanelHeader>
          <div className="flex flex-col gap-4 px-4 pb-6 text-label">
            <div className="flex flex-wrap items-center gap-1.5">
              <StatusBadge tone="neutral">{skill.source === "platform" ? t("Platform") : t("Kurumun")}</StatusBadge>
              {skill.category && <StatusBadge tone="neutral">{skill.category}</StatusBadge>}
              <KindBadge kind={skill.kind} />
              {skill.platform && <span className="text-xs text-muted-foreground">v{skill.platform.version}</span>}
              {skill.tenant && <PublishBadge skill={skill.tenant} />}
            </div>
            {skill.tenant && (
              <div className="flex flex-wrap items-center gap-3">
                <Button asChild>
                  <Link to="/skills/$slug" params={{ slug: skill.slug }}>
                    {t("Düzenle")}
                  </Link>
                </Button>
                <span className="text-xs text-muted-foreground">
                  <code>{skill.slug}</code> ·{" "}
                  {t("Son değişiklik: {{date}}", { date: formatDateTime(skill.tenant.changed_at) })}
                </span>
              </div>
            )}
            <p className="text-xs text-muted-foreground">
              {skill.kind === "task"
                ? t("Görev skill'i: asistan bu işi yaparken gerektiğinde yükler.")
                : t("Biçim skill'i: seçilince asistanın talimatına her zaman eklenir.")}
            </p>
            {skill.platform && skill.platform.suggested_for.length > 0 && (
              <p>
                <span className="text-muted-foreground">{t("Önerilen bağlantılar")}: </span>
                {skill.platform.suggested_for.join(", ")}
              </p>
            )}
            {skill.files.length > 0 && (
              <div className="flex flex-col gap-1">
                <span className="text-xs font-medium text-muted-foreground">{t("Dosyalar")}</span>
                <ul className="flex flex-wrap gap-1.5 font-mono text-xs">
                  {skill.files.map((f) => (
                    <li key={f} className="rounded border bg-muted/40 px-1.5 py-0.5">
                      {f}
                    </li>
                  ))}
                </ul>
              </div>
            )}
            <section aria-label={t("Yönerge")} className="flex flex-col gap-1">
              <span className="text-xs font-medium text-muted-foreground">{t("Yönerge")}</span>
              <div className="rounded-lg border bg-card p-3">
                <RichText text={skill.body} />
              </div>
            </section>
          </div>
        </>
      )}
    </SidePanel>
  )
}
