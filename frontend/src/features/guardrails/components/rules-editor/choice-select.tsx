/** Eylem seçimi (kapalı / işaretle / engelle, kapalı / maskele / engelle): değer kümesi ve etiketi çağırandan; tabanın
 * altındaki seçenekler kapalı (`below`). */
import { useTranslation } from "react-i18next"

import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select"
import { oneOf } from "@/lib/lookup"

export function ChoiceSelect<A extends string>({
  value,
  options,
  labels,
  label,
  onChange,
  disabled,
  below,
}: {
  value: A
  options: readonly A[]
  labels: Record<A, string>
  label: string
  onChange: (next: A) => void
  disabled?: boolean
  /** Bu seçenek seçilemez mi (tabanın altında) */
  below?: (option: A) => boolean
}) {
  const { t } = useTranslation()
  return (
    <NativeSelect
      size="sm"
      aria-label={label}
      value={value}
      disabled={disabled}
      onChange={(e) => {
        const next = e.target.value
        if (oneOf(options, next)) onChange(next)
      }}
      className="w-32 shrink-0 text-label"
    >
      {options.map((o) => (
        <NativeSelectOption key={o} value={o} disabled={below?.(o)}>
          {t(labels[o])}
        </NativeSelectOption>
      ))}
    </NativeSelect>
  )
}
