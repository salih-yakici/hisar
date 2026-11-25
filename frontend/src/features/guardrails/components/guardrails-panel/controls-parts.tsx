/** Koruma kuralı kontrolleri (ADR-019): eylem seçimi ve kapsam anahtarı. */
import { useId } from "react"
import { useTranslation } from "react-i18next"
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select"
import { Switch } from "@/components/ui/switch"
import { ACTION_LABELS } from "@/features/guardrails/schemas"
import { guardrailCustomRuleIOActionValues } from "@/lib/api-types.gen"
import type { GuardrailAction } from "@/features/guardrails/types"
import { oneOf } from "@/lib/lookup"

export function ActionSelect({
  value,
  onChange,
  label,
  disabled,
}: {
  value: GuardrailAction
  onChange: (a: GuardrailAction) => void
  label: string
  disabled?: boolean
}) {
  const { t } = useTranslation()
  return (
    <NativeSelect
      aria-label={label}
      value={value}
      disabled={disabled}
      onChange={(e) => {
        const next = e.target.value
        if (oneOf(guardrailCustomRuleIOActionValues, next)) onChange(next)
      }}
      className="h-8 w-32 text-label"
    >
      {guardrailCustomRuleIOActionValues.map((a) => (
        <NativeSelectOption key={a} value={a}>
          {t(ACTION_LABELS[a])}
        </NativeSelectOption>
      ))}
    </NativeSelect>
  )
}
export function ScopeToggle({
  checked,
  onChange,
  title,
  body,
}: {
  checked: boolean
  onChange: (v: boolean) => void
  title: string
  body: string
}) {
  const id = useId()
  return (
    <div className="flex items-start justify-between gap-4">
      <label htmlFor={id} className="flex min-w-0 flex-col gap-0.5">
        <span className="text-sm font-medium">{title}</span>
        <span className="text-xs text-muted-foreground">{body}</span>
      </label>
      <Switch id={id} checked={checked} onCheckedChange={onChange} aria-label={title} />
    </div>
  )
}
