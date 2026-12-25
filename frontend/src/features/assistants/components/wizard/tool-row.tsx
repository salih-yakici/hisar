/** Yetenekler › Araçlar satırı (ARC): simge, ad, rozetler, açıklama; sağda anahtar. Seçiliyken uzun açıklama ve satırın
 * kendi ayarları altında (klavye sırasında anahtardan sonra). Anahtarın erişilebilir adı yalnızca `title`, açıklaması `help` (seçiliyken `detail` de). */
import type { ReactNode } from "react"
import type { LucideIcon } from "lucide-react"
import { cn } from "cn"

import { Switch } from "@/components/ui/switch"

export function ToolRow({
  id,
  icon: Icon,
  checked,
  onChange,
  title,
  help,
  detail,
  badges,
  disabled,
  children,
}: {
  id: string
  icon: LucideIcon
  checked: boolean
  onChange: (on: boolean) => void
  title: string
  help: string
  detail?: string
  badges?: ReactNode
  disabled?: boolean
  children?: ReactNode
}) {
  const open = checked && !!detail
  return (
    <div className="flex items-start gap-3 border-t px-4 py-3 sm:px-5">
      <span
        className={cn(
          "flex size-9 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary",
          disabled && "opacity-60"
        )}
      >
        <Icon aria-hidden className="size-4" />
      </span>
      <div className="flex min-w-0 flex-1 flex-col gap-2">
        <div className="flex items-start gap-3">
          <div className={cn("flex min-w-0 flex-1 flex-col gap-0.5", disabled && "opacity-60")}>
            <span className="flex flex-wrap items-center gap-1.5">
              <label id={`${id}-title`} htmlFor={id} className="text-sm font-medium break-words">
                {title}
              </label>
              {badges}
            </span>
            <span id={`${id}-help`} title={help} className="line-clamp-2 text-label break-words text-muted-foreground">
              {help}
            </span>
          </div>
          <Switch
            id={id}
            className="relative mt-1 after:absolute after:-inset-3.5"
            aria-labelledby={`${id}-title`}
            aria-describedby={open ? `${id}-help ${id}-detail` : `${id}-help`}
            checked={checked}
            onCheckedChange={onChange}
            disabled={disabled}
          />
        </div>
        {open && (
          <p id={`${id}-detail`} className="text-label break-words text-muted-foreground">
            {detail}
          </p>
        )}
        {children && <div className="flex flex-col gap-2 empty:hidden">{children}</div>}
      </div>
    </div>
  )
}
