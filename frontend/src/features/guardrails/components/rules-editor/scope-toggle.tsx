import { useId } from "react"

import { Switch } from "@/components/ui/switch"

/** Kapsam anahtarı: başlık, açıklama ve anahtar (etiket anahtara bağlı). */
export function ScopeToggle({
  checked,
  onChange,
  title,
  body,
  disabled,
}: {
  checked: boolean
  onChange: (v: boolean) => void
  title: string
  body: string
  disabled?: boolean
}) {
  const id = useId()
  return (
    <div className="flex items-start justify-between gap-4">
      <label htmlFor={id} className="flex min-w-0 flex-col gap-0.5">
        <span className="text-sm font-medium">{title}</span>
        <span className="text-xs text-muted-foreground">{body}</span>
      </label>
      <Switch id={id} checked={checked} onCheckedChange={onChange} disabled={disabled} />
    </div>
  )
}
