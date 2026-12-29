import type { ReactNode } from "react"
import { useTranslation } from "react-i18next"

import { CategoryIcon } from "@/components/shared/category-icon"
import { StatusBadge } from "@/components/shared/status-badge"
import {
  SidePanel,
  SidePanelDescription,
  SidePanelFooter,
  SidePanelHeader,
  SidePanelTitle,
} from "@/components/shared/side-panel"
import type { Template } from "../types"
import { TemplateBadges, TemplateDetails, type SkillName } from "./template-preview"

/**
 * Şablonun sağdan açılan ayrıntı paneli (SGT): başlık, tam açıklama, ayrıntılar, isteğe bağlı hazırlık bölümü; eylemler
 * altta sabit. Esc, X ve dışına tıklama kapatır; odak panelde kalır ve kapanınca karta döner (Radix Dialog).
 */
export function TemplatePanel({
  template: tpl,
  onClose,
  actions,
  readiness,
  skillName,
}: {
  template: Template | null
  onClose: () => void
  actions: (template: Template) => ReactNode
  /** Kurumda hazırlık bölümü (yöneticiye) */
  readiness?: (template: Template) => ReactNode
  skillName: SkillName
}) {
  const { t } = useTranslation()
  return (
    <SidePanel
      plain
      open={tpl !== null}
      onOpenChange={(o) => !o && onClose()}
      className="gap-0 data-[side=right]:w-full data-[side=right]:sm:max-w-xl"
    >
      {tpl && (
        <>
          <SidePanelHeader className="flex-row items-start gap-3 border-b p-5 pr-12">
            <CategoryIcon category={tpl.category} className="size-11" />
            <div className="flex min-w-0 flex-1 flex-col gap-1.5">
              <div className="flex flex-wrap items-center gap-1.5">
                <StatusBadge tone="neutral">{tpl.category}</StatusBadge>
                <TemplateBadges template={tpl} />
              </div>
              <SidePanelTitle className="text-lg leading-snug font-semibold break-words">{tpl.name}</SidePanelTitle>
            </div>
          </SidePanelHeader>
          <div className="flex min-h-0 flex-1 flex-col gap-6 overflow-y-auto overscroll-contain p-5">
            <SidePanelDescription className="text-sm text-foreground">{tpl.description}</SidePanelDescription>
            <TemplateDetails template={tpl} skillName={skillName} />
            {readiness?.(tpl)}
          </div>
          <SidePanelFooter className="mt-0 flex-row flex-wrap items-center justify-end gap-2 border-t bg-popover p-5">
            {!tpl.verified && (
              <p className="basis-full text-xs text-muted-foreground">
                {t("Önizleme: değerlendirme seti tamamlanınca “Doğrulanmış” olur.")}
              </p>
            )}
            {actions(tpl)}
          </SidePanelFooter>
        </>
      )}
    </SidePanel>
  )
}
