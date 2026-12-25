/** Tek seçimli süzgeç çipleri (göz atma düzeni, Araçlar listesi). `showLabel`: ad çiplerin önünde de yazılır. */
import { cn } from "cn"

export interface FilterOption {
  value: string
  label: string
  count?: number
  disabled?: boolean
}

export function FilterChips({
  label,
  options,
  value,
  onChange,
  showLabel = false,
}: {
  label: string
  options: readonly FilterOption[]
  value: string
  onChange: (value: string) => void
  showLabel?: boolean
}) {
  return (
    <div role="radiogroup" aria-label={label} className="flex flex-wrap items-center gap-1.5">
      {showLabel && <span className="mr-1 text-xs text-muted-foreground">{label}</span>}
      {options.map((o) => (
        <button
          key={o.value || "all"}
          type="button"
          role="radio"
          aria-checked={value === o.value}
          disabled={o.disabled}
          onClick={() => onChange(o.value)}
          className={cn(
            "h-7 rounded-full border px-2.5 text-xs transition-[background-color,border-color,color] duration-150 outline-none focus-visible:ring-3 focus-visible:ring-ring/50 disabled:cursor-not-allowed disabled:opacity-50",
            value === o.value
              ? "border-primary bg-primary/10 font-medium text-primary"
              : "bg-card text-muted-foreground hover:text-foreground"
          )}
        >
          {o.label}
          {o.count != null && <span className="ml-1 tabular-nums opacity-70">{o.count}</span>}
        </button>
      ))}
    </div>
  )
}
