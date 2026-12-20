/** Sihirbaz adımı: yetenekler (araçlar, skill'ler, bağlı sistemler, kod çalıştırma, alt asistanlar). */
import { useWatch } from "react-hook-form"
import { useTranslation } from "react-i18next"
import { BrowserCard } from "@/features/assistants/components/wizard/browser-card"
import { WebSearchCard } from "@/features/assistants/components/wizard/web-search-card"
import { PresentationCard } from "@/features/assistants/components/wizard/presentation-card"
import { OutcomeCard } from "@/features/assistants/components/wizard/outcome-card"
import { VoiceChannelCard } from "@/features/assistants/components/wizard/voice-channel-card"
import { CodeExecCard } from "@/features/assistants/components/wizard/code-exec-card"
import { McpPicker } from "@/features/assistants/components/wizard/mcp-picker"
import { DelegatesCard } from "@/features/assistants/components/wizard/delegates-card"
import { SkillsSection } from "@/features/assistants/components/wizard/skills-section"
import { ToolsSection } from "@/features/assistants/components/wizard/tools-section"
import { StepHead } from "@/features/assistants/components/wizard/wizard-parts"
import type { Form } from "@/features/assistants/components/wizard/wizard-parts"
import { InlineError } from "@/components/shared/inline-error"

export function StepCapabilities({
  form,
  self,
  codeExecAvailable = true,
  browserAvailable = false,
  browserNoDomains = false,
  webSearchAvailable = false,
  presentationsAvailable = false,
  canManagePresentations = false,
}: {
  form: Form
  self?: string
  codeExecAvailable?: boolean
  browserAvailable?: boolean
  browserNoDomains?: boolean
  webSearchAvailable?: boolean
  presentationsAvailable?: boolean
  canManagePresentations?: boolean
}) {
  const { t } = useTranslation()
  const voiceOn = useWatch({ control: form.control, name: "voice.enabled" }) // sonuç kartı yalnızca ses kanalıyla (K13)
  return (
    <>
      <StepHead
        title={t("Yetenekler")}
        body={t("Araçlar asistanın yapabildikleri; skill'ler nasıl cevap vereceğini belirleyen hazır yönergeler.")}
      />
      <ToolsSection form={form} />
      <SkillsSection form={form} />
      <McpPicker form={form} />
      <CodeExecCard form={form} available={codeExecAvailable} />
      <BrowserCard form={form} available={browserAvailable} noDomains={browserNoDomains} />
      <WebSearchCard form={form} installed={webSearchAvailable} />
      <PresentationCard form={form} installed={presentationsAvailable} canManage={canManagePresentations} />
      <VoiceChannelCard form={form} />
      {voiceOn ? (
        <OutcomeCard form={form} />
      ) : (
        form.formState.errors.outcome && (
          <InlineError>{t("Görüşme sonucu şemasında hata var: düzeltmek için ses kanalını aç.")}</InlineError>
        )
      )}
      <DelegatesCard form={form} self={self} />
    </>
  )
}
