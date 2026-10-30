import { ArrowRightIcon, TriangleAlertIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { cn } from "cn"

export interface Attention {
  tone: "warn" | "bad"
  text: string
  /** Varsa satır tıklanır (ör. ilgili asistanın görünümü) */
  action?: () => void
}

/** Dikkat şeridi (Analitik): dönem içindeki sıçramalar ve eşik aşan asistanlar. Hiçbiri yoksa görünmez. */
export function AttentionStrip({ items }: { items: Attention[] }) {
  const { t } = useTranslation()
  if (items.length === 0) return null
  return (
    <section
      aria-labelledby="attention-title"
      className="flex flex-col gap-2 rounded-xl border border-warning/30 bg-warning/5 p-4"
    >
      <h2 id="attention-title" className="flex items-center gap-2 text-sm font-semibold">
        <TriangleAlertIcon aria-hidden className="size-4 text-warning" />
        {t("Dikkat")}
      </h2>
      <ul className="flex flex-col gap-1">
        {items.map((item, i) => (
          <li key={i}>
            {item.action ? (
              <button
                type="button"
                onClick={item.action}
                className={cn(
                  "flex items-center gap-1.5 rounded-sm text-left text-sm outline-none hover:underline focus-visible:ring-3 focus-visible:ring-ring/50",
                  item.tone === "bad" && "text-destructive"
                )}
              >
                {item.text}
                <ArrowRightIcon aria-hidden className="size-3.5 shrink-0" />
              </button>
            ) : (
              <p className={cn("text-sm", item.tone === "bad" && "text-destructive")}>{item.text}</p>
            )}
          </li>
        ))}
      </ul>
    </section>
  )
}
