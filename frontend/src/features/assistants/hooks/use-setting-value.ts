/** Tek değerli ayarın okunur değeri (fark görünümü ve yan yana kurma aynı metni yazar). */
import { useTranslation } from "react-i18next"

import { lookup } from "@/lib/lookup"
import { useModelLabel } from "@/lib/models/hooks"
import { REASONING } from "@/lib/models/reasoning"
import { planModeLabel } from "../plan-mode"
import { retrievalLabel } from "../retrieval"

export function useSettingValue() {
  const { t } = useTranslation()
  const modelLabel = useModelLabel()
  return (field: string, v: string | null) => {
    const value = v ?? ""
    if (field === "reasoning_effort") {
      const level = lookup(REASONING, value)
      return level ? t(level) : t("Model varsayılanı")
    }
    if (field === "model") return modelLabel(value)
    if (field === "output_format") return value === "text" ? t("Düz metin") : t("Biçimli (markdown)")
    if (field === "retrieval_mode") return t(retrievalLabel(value))
    if (field === "plan_mode") return t(planModeLabel(value))
    if (field === "context_keep_pct" && value === "") return t("Kurum ayarı")
    if (value === "true") return t("Açık")
    if (value === "false") return t("Kapalı")
    return value
  }
}
