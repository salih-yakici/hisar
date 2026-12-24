/** Genel sohbette düşünme (RE, ADR-026 eki): seçenekler genel sohbetin rolünün modelinden; yeteneği olmayan ya da
 * liste yüklenmemişken alan görünmez ve PUT'a anahtar gitmez (kayıtlı değer değişmez). Varsayılan model varsayılanı
 * (Qwen4: Kapalı, K1). */
import { Controller, type UseFormReturn } from "react-hook-form"
import { useTranslation } from "react-i18next"

import { FormField } from "@/components/shared/form-field"
import { ReasoningOptions } from "@/components/shared/reasoning-options"
import { NativeSelect } from "@/components/ui/native-select"
import { useAvailableModelsQuery } from "@/lib/models/hooks"
import { GENERAL_ASSISTANT_ROLE, reasoningSpecFor, type ReasoningSpec } from "@/lib/models/reasoning"
import type { GeneralAssistantFormValues } from "../schemas"

/** Genel sohbetin modelinin yeteneği; yoksa ya da bilinmiyorsa null. */
export function useGeneralReasoningSpec(): ReasoningSpec | null {
  const models = useAvailableModelsQuery().data
  return reasoningSpecFor(models, GENERAL_ASSISTANT_ROLE) ?? null
}

export function GeneralReasoningField({
  form,
  spec,
  disabled,
}: {
  form: UseFormReturn<GeneralAssistantFormValues>
  spec: ReasoningSpec
  disabled: boolean
}) {
  const { t } = useTranslation()
  return (
    <div className="sm:max-w-[50%]">
      <FormField
        id="general-assistant-reasoning"
        label={t("Genel sohbette düşünme")}
        error={form.formState.errors.reasoning_effort?.message}
        help={t("Yüksek seviye daha uzun sürer ve daha çok jeton harcar.")}
      >
        {(aria) => (
          // Controller: devre dışı alanın değeri de formda kalır (register'da disabled alan undefined döner)
          <Controller
            control={form.control}
            name="reasoning_effort"
            render={({ field }) => (
              <NativeSelect
                id="general-assistant-reasoning"
                disabled={disabled}
                {...aria}
                name={field.name}
                ref={field.ref}
                value={field.value}
                onChange={field.onChange}
                onBlur={field.onBlur}
              >
                <ReasoningOptions spec={spec} />
              </NativeSelect>
            )}
          />
        )}
      </FormField>
    </div>
  )
}
