/** Sihirbaz adımı: yetenekler (ATA) — katlı beş bölüm: Araçlar, Bağlı sistemler, Skill'ler, Alt asistanlar, Sesli
 * görüşme. Başlıkta seçilenlerin adı; hatalı bölüm açılır. */
import { useTranslation } from "react-i18next"
import { McpPicker } from "@/features/assistants/components/wizard/mcp-picker"
import { DelegatesCard } from "@/features/assistants/components/wizard/delegates-card"
import { SkillsSection } from "@/features/assistants/components/wizard/skills-section"
import { ToolsSection, type ToolsSectionProps } from "@/features/assistants/components/wizard/tools-section"
import { VoiceSection } from "@/features/assistants/components/wizard/voice-section"
import { StepHead } from "@/features/assistants/components/wizard/wizard-parts"

export function StepCapabilities({ self, ...tools }: ToolsSectionProps & { self?: string }) {
  const { t } = useTranslation()
  const { form } = tools
  return (
    <>
      <StepHead
        title={t("Yetenekler")}
        body={t("Araçlar asistanın yapabildikleri; skill'ler nasıl cevap vereceğini belirleyen hazır yönergeler.")}
      />
      <ToolsSection {...tools} />
      <McpPicker form={form} />
      <SkillsSection form={form} />
      <DelegatesCard form={form} self={self} />
      <VoiceSection form={form} />
    </>
  )
}
