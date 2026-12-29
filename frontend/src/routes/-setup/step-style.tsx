import { Controller } from "react-hook-form"
import { useTranslation } from "react-i18next"

import { FormField } from "@/components/shared/form-field"
import { Textarea } from "@/components/ui/textarea"
import { STYLE_MAX, toneOf, TONES } from "./draft"
import { StepActions, StepHead, type StepProps } from "./setup-parts"

export function StepStyle({ form, onBack, onSkip }: StepProps) {
  const { t } = useTranslation()
  return (
    <>
      <StepHead step={1} title={t("Nasıl konuşsun?")} lead={t("Bir üslup seç, istersen cümleleri kendin düzelt.")} />
      <Controller
        control={form.control}
        name="style"
        render={({ field, fieldState }) => (
          <>
            <div role="radiogroup" aria-label={t("Üslup")} className="setup-tones">
              {TONES.map((tone) => (
                <label key={tone.id}>
                  <input
                    type="radio"
                    name="setup-tone"
                    checked={toneOf(field.value)?.id === tone.id}
                    onChange={() => field.onChange(tone.text)}
                  />
                  <b>{t(tone.label)}</b>
                  <span className="text-label text-(--text-subtle)">{t(tone.hint)}</span>
                </label>
              ))}
            </div>
            <FormField id="setup-style" label={t("Talimata eklenecek metin")} error={fieldState.error?.message}>
              {(aria) => (
                <Textarea
                  id="setup-style"
                  rows={4}
                  maxLength={STYLE_MAX}
                  className="setup-field min-h-28"
                  {...aria}
                  {...field}
                />
              )}
            </FormField>
          </>
        )}
      />
      <StepActions next={t("Devam")} onBack={onBack} onSkip={onSkip} />
    </>
  )
}
