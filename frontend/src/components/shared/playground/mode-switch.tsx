/** Playground sekmesi: asistan ya da düz model. */
import { BotIcon, CpuIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { cn } from "cn"

export type PlaygroundMode = "asistan" | "model"
export function ModeSwitch({ mode, onChange }: { mode: PlaygroundMode; onChange: (m: PlaygroundMode) => void }) {
  const { t } = useTranslation()
  const items = [
    { value: "asistan", label: t("Asistan"), icon: BotIcon },
    { value: "model", label: t("Düz model"), icon: CpuIcon },
  ] as const
  return (
    <div role="group" aria-label={t("Deneme türü")} className="grid grid-cols-2 gap-1 rounded-lg bg-secondary p-1">
      {items.map((i) => (
        <button
          key={i.value}
          type="button"
          aria-pressed={mode === i.value}
          onClick={() => onChange(i.value)}
          className={cn(
            "flex h-9 items-center justify-center gap-1.5 rounded-md text-sm transition-[background-color,color,box-shadow] duration-150 outline-none focus-visible:ring-3 focus-visible:ring-ring/50",
            mode === i.value
              ? "bg-card font-medium text-foreground shadow-xs"
              : "text-muted-foreground hover:text-foreground"
          )}
        >
          <i.icon aria-hidden className="size-4" />
          {i.label}
        </button>
      ))}
    </div>
  )
}
