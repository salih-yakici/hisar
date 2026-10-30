import { useId } from "react"
import { useTranslation } from "react-i18next"

import { Label } from "@/components/ui/label"
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select"

export const GENERAL_VALUE = "general"

export interface PickerOption {
  value: string
  label: string
}

/**
 * "Kiminle konuşuyorsun?" (ADR-037): genel asistan (kurum açıksa) + kurumun asistanları. Geçmişten açılmış bir
 * koleksiyon sohbeti varsa o da seçenek olarak görünür (`extra`).
 */
export function TargetPicker({
  value,
  onChange,
  generalEnabled,
  assistants,
  extra,
}: {
  value: string
  onChange: (value: string) => void
  generalEnabled: boolean
  assistants: PickerOption[]
  extra?: PickerOption
}) {
  const { t } = useTranslation()
  const id = useId()
  return (
    <div className="flex min-w-0 flex-col gap-1.5 sm:max-w-sm">
      <Label htmlFor={id} className="text-[13px] text-muted-foreground">
        {t("Kiminle konuşuyorsun?")}
      </Label>
      <NativeSelect id={id} value={value} onChange={(e) => onChange(e.target.value)}>
        {generalEnabled && <NativeSelectOption value={GENERAL_VALUE}>{t("Genel asistan")}</NativeSelectOption>}
        {assistants.map((a) => (
          <NativeSelectOption key={a.value} value={a.value}>
            {a.label}
          </NativeSelectOption>
        ))}
        {extra && <NativeSelectOption value={extra.value}>{extra.label}</NativeSelectOption>}
      </NativeSelect>
    </div>
  )
}
