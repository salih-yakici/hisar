/** Sihirbazın ortak parçaları: adım başlığı, açma kartı, yetenek bölümü, özet satırı. */
import { useState } from "react"
import type { ReactNode } from "react"
import type { UseFormReturn } from "react-hook-form"
import { ChevronDownIcon } from "lucide-react"
import type { LucideIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { cn } from "cn"
import type { WizardValues } from "@/features/assistants/schemas"

export type Form = UseFormReturn<WizardValues>
export function StepHead({ title, body }: { title: string; body: string }) {
  return (
    <div className="flex flex-col gap-1">
      <h2 className="text-lg font-semibold">{title}</h2>
      <p className="text-sm text-muted-foreground">{body}</p>
    </div>
  )
}
export function ToggleCard({
  checked,
  onChange,
  title,
  body,
  badges,
}: {
  checked: boolean
  onChange: (on: boolean) => void
  title: string
  body: string
  badges?: ReactNode
}) {
  return (
    <label
      className={cn(
        "flex cursor-pointer items-start gap-3 rounded-lg border p-3 transition-[border-color,background-color] duration-150 has-[:disabled]:cursor-not-allowed has-[:focus-visible]:ring-3 has-[:focus-visible]:ring-ring/50",
        checked ? "border-primary/50 bg-primary/5" : "hover:border-border-strong"
      )}
    >
      <input
        type="checkbox"
        className="mt-0.5 size-4 shrink-0 accent-[var(--primary)]"
        checked={checked}
        onChange={(e) => onChange(e.target.checked)}
      />
      <span className="flex flex-col gap-0.5">
        <span className="flex flex-wrap items-center gap-1.5 text-sm font-medium">
          {title}
          {badges}
        </span>
        <span className="text-xs text-muted-foreground">{body}</span>
      </span>
    </label>
  )
}
/**
 * Yetenekler adımında açılır kapanır grup: başlıkta ad ve seçili sayısı, tıklanınca seçenekler. Kapalı başlar;
 * hata varsa açılır (hata başlığın altında her zaman görünür).
 */
export function CapabilitySection({
  id,
  icon: Icon,
  title,
  selected,
  total,
  error,
  children,
}: {
  id: string
  icon: LucideIcon
  title: string
  selected: number
  total?: number
  error?: string
  children: ReactNode
}) {
  const { t } = useTranslation()
  const [open, setOpen] = useState(false)
  const expanded = open || !!error
  return (
    <section className={cn("rounded-xl border bg-card", error && "border-destructive/50")}>
      <button
        type="button"
        id={`${id}-title`}
        aria-expanded={expanded}
        aria-controls={id}
        onClick={() => setOpen(!expanded)}
        className="flex w-full items-center gap-3 rounded-xl px-4 py-3 text-left outline-none hover:bg-accent/50 focus-visible:ring-3 focus-visible:ring-ring/50"
      >
        <span className="flex size-8 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary">
          <Icon aria-hidden className="size-4" />
        </span>
        <span className="flex min-w-0 flex-1 flex-col">
          <span className="text-sm font-medium">{title}</span>
          <span className="text-xs text-muted-foreground">
            {selected > 0
              ? total != null
                ? t("{{count}} / {{total}} seçili", { count: selected, total })
                : t("{{count}} seçili", { count: selected })
              : t("Seçili yok")}
          </span>
        </span>
        <ChevronDownIcon
          aria-hidden
          className={cn("size-4 shrink-0 text-muted-foreground transition-transform", expanded && "rotate-180")}
        />
      </button>
      {error && <p className="px-4 pb-2 text-xs text-destructive">{t(error)}</p>}
      <fieldset id={id} hidden={!expanded} className="border-t px-4 py-4">
        <legend className="sr-only">{title}</legend>
        {children}
      </fieldset>
    </section>
  )
}
export function SummaryRow({ label, value, children }: { label: string; value: string; children?: React.ReactNode }) {
  return (
    <div className="flex flex-col gap-0.5">
      <span className="text-xs text-muted-foreground">{label}</span>
      <span className="font-medium">{value}</span>
      {children && <span className="truncate text-xs text-muted-foreground">{children}</span>}
    </div>
  )
}
