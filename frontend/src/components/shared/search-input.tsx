/** Büyüteçli arama kutusu (göz atma düzeni, Araçlar listesi). */
import type { Ref } from "react"
import { SearchIcon } from "lucide-react"
import { cn } from "cn"

import { Input } from "@/components/ui/input"

export function SearchInput({
  label,
  placeholder,
  value,
  onChange,
  className,
  ref,
}: {
  label: string
  placeholder: string
  value: string
  onChange: (value: string) => void
  className?: string
  /** Kutunun kendisi (ör. süzgeç temizlenince odak) */
  ref?: Ref<HTMLInputElement>
}) {
  return (
    <div className={cn("relative min-w-56 flex-1", className)}>
      <SearchIcon
        aria-hidden
        className="pointer-events-none absolute top-1/2 left-2.5 size-4 -translate-y-1/2 text-muted-foreground"
      />
      <Input
        ref={ref}
        type="search"
        aria-label={label}
        placeholder={placeholder}
        className="pl-8"
        maxLength={100}
        value={value}
        onChange={(e) => onChange(e.target.value)}
      />
    </div>
  )
}
