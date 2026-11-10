/** Analitik grafik kartı (yeniden tasarım, seviye 1–2): başlık, tek kalın yorum cümlesi (veriden, kurala dayalı) ve
 * isteğe bağlı açıklama, renk anahtarı, gövde, dipnot. Ses ekranlarında üst çizgi ses rengiyle (`accent="voice"`). */
import type { ReactNode } from "react"
import { cn } from "cn"

export type LegendItem = { label: string; color: string }

export function Legend({ items, className }: { items: LegendItem[]; className?: string }) {
  if (items.length < 2) return null // tek seri: başlık adlandırır
  return (
    <ul className={cn("flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted-foreground", className)}>
      {items.map((i) => (
        <li key={i.label} className="flex items-center gap-1.5">
          <span aria-hidden className="size-2.5 rounded-[3px]" style={{ background: i.color }} />
          {i.label}
        </li>
      ))}
    </ul>
  )
}

export function ChartCard({
  id,
  title,
  takeaway,
  note,
  legend,
  actions,
  footnote,
  accent,
  className,
  children,
}: {
  id: string
  title: string
  /** Grafiğin ne anlattığı: tek cümle, kalın */
  takeaway?: ReactNode
  /** Yorumun devamı (ince) */
  note?: ReactNode
  legend?: LegendItem[]
  /** Sağ üst: ölçü seçici vb. */
  actions?: ReactNode
  /** Altta: "tıklayınca ne olur" ya da kaynak */
  footnote?: ReactNode
  accent?: "voice"
  className?: string
  children: ReactNode
}) {
  return (
    <section
      aria-labelledby={id}
      className={cn(
        "flex min-w-0 flex-col gap-3.5 rounded-xl border bg-card p-5 shadow-xs",
        accent === "voice" && "border-t-[3px] border-t-voice",
        className
      )}
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex min-w-0 flex-col gap-0.5">
          <h2 id={id} className="text-base font-semibold">
            {title}
          </h2>
          {(takeaway || note) && (
            <p className="text-[13px] text-muted-foreground">
              {takeaway && <strong className="font-semibold text-foreground">{takeaway}</strong>}
              {takeaway && note ? " " : null}
              {note}
            </p>
          )}
        </div>
        {(actions || legend) && (
          <div className="flex flex-col items-end gap-2">
            {actions}
            {legend && <Legend items={legend} />}
          </div>
        )}
      </div>
      {children}
      {footnote && <p className="text-xs text-muted-foreground">{footnote}</p>}
    </section>
  )
}
