/** Düşünme seçiminin seçenekleri (RE): boş = model varsayılanı (adıyla), ardından modelin desteklediği seviyeler.
 * Sihirbaz, ses kanalı kartı ve genel asistan ayarı aynı listeyi çizer. */
import { useTranslation } from "react-i18next"

import { NativeSelectOption } from "@/components/ui/native-select"
import { REASONING, type ReasoningSpec } from "@/lib/models/reasoning"

export function ReasoningOptions({ spec }: { spec: ReasoningSpec }) {
  const { t } = useTranslation()
  return (
    <>
      <NativeSelectOption value="">
        {t("Model varsayılanı ({{level}})", { level: t(REASONING[spec.default]) })}
      </NativeSelectOption>
      {spec.levels.map((level) => (
        <NativeSelectOption key={level} value={level}>
          {t(REASONING[level])}
        </NativeSelectOption>
      ))}
    </>
  )
}
