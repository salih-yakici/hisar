/** Yetenekler › Sesli görüşme bölümü (ATA): ses kanalı ve görüşme sonucu kartları bugünkü gibi; ses kanalının ya da
 * sonuç şemasının hatası bölümü açar. */
import { useWatch } from "react-hook-form"
import { AudioLinesIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { InlineError } from "@/components/shared/inline-error"
import { OutcomeCard } from "@/features/assistants/components/wizard/outcome-card"
import { VoiceChannelCard } from "@/features/assistants/components/wizard/voice-channel-card"
import { CapabilitySection } from "@/features/assistants/components/wizard/wizard-parts"
import type { Form } from "@/features/assistants/components/wizard/wizard-parts"

export function VoiceSection({ form }: { form: Form }) {
  const { t } = useTranslation()
  const { errors } = form.formState
  const voiceOn = useWatch({ control: form.control, name: "voice.enabled" }) // sonuç kartı yalnızca ses kanalıyla (K13)
  return (
    <CapabilitySection
      id="capability-voice"
      icon={AudioLinesIcon}
      title={t("Sesli görüşme")}
      summary={voiceOn ? t("Açık") : t("Kapalı")}
      invalid={!!errors.voice || !!errors.outcome}
    >
      <div className="flex flex-col gap-3">
        <VoiceChannelCard form={form} />
        {voiceOn ? (
          <OutcomeCard form={form} />
        ) : (
          errors.outcome && (
            <InlineError>{t("Görüşme sonucu şemasında hata var: düzeltmek için ses kanalını aç.")}</InlineError>
          )
        )}
      </div>
    </CapabilitySection>
  )
}
