/** Formdaki ayarın seçilen tabandan farkı (IAK yan yana kurma): ad ve gösterilebiliyorsa değer. Taban, kayıtlı taslak ya
 * da sürüm ayrıntısıdır (ikisi de görür kademesi ister); okunamazsa null, ekran fark yazmaz. */
import type { ReactNode } from "react"
import { useTranslation } from "react-i18next"

import type { components } from "@/lib/api-types.gen"
import { definitionFieldLabel } from "@/lib/definition-fields"
import { useVersion } from "../hooks/use-assistants"
import { useSettingValue } from "../hooks/use-setting-value"
import { type ChangedSetting, changesBetween } from "../lifecycle"
import type { Assistant, AssistantDraft } from "../types"

export type EvaluationBase = components["schemas"]["EvalTarget"]
export type FormChange = { name: string; value?: string }

export function FormChanges({
  assistant,
  form,
  base,
  children,
}: {
  assistant: Assistant
  form: AssistantDraft
  base: EvaluationBase
  children: (changes: FormChange[] | null) => ReactNode
}) {
  const { t } = useTranslation()
  const settingValue = useSettingValue()
  const number =
    base === "production" ? assistant.published_version : base === "test" ? assistant.test_version : undefined
  const version = useVersion(assistant.id, number ?? null)
  const before = base === "draft" ? assistant : version.data
  if (!before) return children(null)
  const row = ({ field, from, to }: ChangedSetting): FormChange => ({
    name: t(definitionFieldLabel(field)),
    ...(from !== undefined &&
      to !== undefined && { value: `${settingValue(field, from)} → ${settingValue(field, to)}` }),
  })
  // Aynı ada düşen alanlar bir kez yazılır
  return children([
    ...new Map(
      changesBetween(before, form)
        .map(row)
        .map((r) => [r.name, r])
    ).values(),
  ])
}
