import { useId } from "react"

import { Switch } from "@/components/ui/switch"
import { FloorLock } from "./floor-lock"

/** Kapsam anahtarı: başlık, açıklama ve anahtar (etiket anahtara bağlı). */
export function ScopeToggle({
  checked,
  onChange,
  title,
  body,
  disabled,
  locked = false,
}: {
  checked: boolean
  onChange: (v: boolean) => void
  title: string
  body: string
  disabled?: boolean
  /** Tabandan açık: kilit rozeti */
  locked?: boolean
}) {
  const id = useId()
  return (
    <div className="flex items-start justify-between gap-4">
      <label htmlFor={id} className="flex min-w-0 flex-col gap-0.5">
        <span className="flex flex-wrap items-center gap-2 text-sm font-medium">
          {title}
          {locked && <FloorLock />}
        </span>
        <span className="text-xs text-muted-foreground">{body}</span>
      </label>
      <Switch id={id} checked={checked} onCheckedChange={onChange} disabled={disabled} />
    </div>
  )
}
