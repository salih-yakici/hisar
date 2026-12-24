/** Düşünme seçimi (RE, ADR-026 eki): Davranış'ta Model'in yanında ve ses kanalı kartında. Seçenekler seçili modelin
 * yeteneğinden (`GET /models` `reasoning`); yeteneği olmayan ya da liste yüklenmemişken alan görünmez. */
import { useEffect, useRef } from "react"
import { useWatch } from "react-hook-form"
import { useTranslation } from "react-i18next"
import { FormField } from "@/components/shared/form-field"
import { ReasoningOptions } from "@/components/shared/reasoning-options"
import { NativeSelect } from "@/components/ui/native-select"
import { useAvailableModelsQuery } from "@/lib/models/hooks"
import { reasoningForModel, reasoningSpecFor } from "@/lib/models/reasoning"
import type { Form } from "@/features/assistants/components/wizard/wizard-parts"

/** Seçili modelin yeteneği; yoksa ya da bilinmiyorsa null (alan çizilmez). */
function useReasoningSpec(form: Form) {
  const models = useAvailableModelsQuery().data
  const model = useWatch({ control: form.control, name: "model" })
  return reasoningSpecFor(models, model) ?? null
}

/**
 * Sihirbaz boyunca (adımdan bağımsız) seçimi modelle tutarlı tutar. Liste ilk gelince yeni asistanın boş seçimi
 * modelin önerisini alır (K1; taslaktan dönen dolu seçim korunur). Model değişince desteklenmeyen seçim yeni modelin
 * önerisine döner, seste boşalır (`reasoningForModel`); yeteneği olmayan modelde ikisi de boşalır.
 */
export function useReasoningSync(form: Form, fresh: boolean) {
  const models = useAvailableModelsQuery().data
  const model = useWatch({ control: form.control, name: "model" })
  const previous = useRef<string | null>(null)
  useEffect(() => {
    if (!models || previous.current === model) return
    const first = previous.current === null
    previous.current = model
    const spec = reasoningSpecFor(models, model) ?? null
    if (first) {
      if (fresh && spec && form.getValues("reasoning_effort") === "")
        form.resetField("reasoning_effort", { defaultValue: spec.suggested })
      return
    }
    const main = reasoningForModel(form.getValues("reasoning_effort"), spec, fresh ? "new" : "saved")
    form.setValue("reasoning_effort", main, { shouldDirty: true })
    const voice = reasoningForModel(form.getValues("voice.reasoning_effort"), spec, "voice")
    form.setValue("voice.reasoning_effort", voice, { shouldDirty: true })
  }, [form, model, models, fresh])
}

export function ReasoningField({ form }: { form: Form }) {
  const { t } = useTranslation()
  const spec = useReasoningSpec(form)
  if (!spec) return null
  return (
    <FormField
      id="wz-reasoning"
      label={t("Düşünme")}
      error={form.formState.errors.reasoning_effort?.message}
      help={t("Yüksek seviye daha uzun sürer ve daha çok jeton harcar.")}
    >
      {(aria) => (
        <NativeSelect id="wz-reasoning" {...aria} {...form.register("reasoning_effort")}>
          <ReasoningOptions spec={spec} />
        </NativeSelect>
      )}
    </FormField>
  )
}

export function VoiceReasoningField({ form }: { form: Form }) {
  const { t } = useTranslation()
  const spec = useReasoningSpec(form)
  if (!spec) return null
  return (
    <div className="sm:max-w-[50%]">
      <FormField
        id="wz-voice-reasoning"
        label={t("Seste düşünme")}
        error={form.formState.errors.voice?.reasoning_effort?.message}
        help={t("Açmak cevabı geciktirir; seste Kapalı önerilir.")}
      >
        {(aria) => (
          <NativeSelect id="wz-voice-reasoning" {...aria} {...form.register("voice.reasoning_effort")}>
            <ReasoningOptions spec={spec} />
          </NativeSelect>
        )}
      </FormField>
    </div>
  )
}
