import { CheckIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { cn } from "cn"

export interface StepDef {
  id: string
  label: string
}

/**
 * Adım göstergesi (DNA › Çok adımlı form): numaralı adımlar, tamamlananlarda ✓, etkin adım dolu daire.
 * Ziyaret edilmiş adıma tıklanarak dönülür; ileri atlama yalnızca adım doğrulanınca (çağıran karar verir).
 */
export function Stepper({
  steps,
  current,
  reached,
  onSelect,
}: {
  steps: StepDef[]
  current: number
  /** En ileri ulaşılmış adım indeksi */
  reached: number
  onSelect: (index: number) => void
}) {
  const { t } = useTranslation()
  return (
    <nav aria-label={t("Adımlar")} className="relative overflow-x-auto pb-1">
      <ol className="flex min-w-max items-center gap-2">
        {steps.map((s, i) => {
          const done = i < current || (i <= reached && i !== current)
          const active = i === current
          const reachable = i <= reached
          return (
            <li key={s.id} className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => reachable && onSelect(i)}
                disabled={!reachable}
                aria-current={active ? "step" : undefined}
                className={cn(
                  "flex items-center gap-2 rounded-full py-1 pr-3 pl-1 text-sm transition-[background-color,color] duration-150 outline-none focus-visible:ring-3 focus-visible:ring-ring/50",
                  reachable && !active && "hover:bg-accent",
                  !reachable && "cursor-not-allowed opacity-60"
                )}
              >
                <span
                  className={cn(
                    "flex size-7 shrink-0 items-center justify-center rounded-full border text-xs font-semibold tabular-nums",
                    active && "border-primary bg-primary text-primary-foreground",
                    done && !active && "border-primary/40 bg-primary/10 text-primary",
                    !active && !done && "text-muted-foreground"
                  )}
                >
                  {done && !active ? <CheckIcon aria-hidden className="size-4" /> : i + 1}
                </span>
                <span className={cn(active ? "font-semibold" : "text-muted-foreground")}>{s.label}</span>
                {done && !active && <span className="sr-only">{t("(tamamlandı)")}</span>}
              </button>
              {i < steps.length - 1 && <span aria-hidden className="h-px w-6 bg-border sm:w-10" />}
            </li>
          )
        })}
      </ol>
    </nav>
  )
}
