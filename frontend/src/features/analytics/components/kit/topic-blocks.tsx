/** Konu blokları (yeniden tasarım): alanı sayıyla orantılı kutular (basit ağaç haritası); dikkat isteyen konu amber
 * çerçeveli (metinle de). Kutu tıklanırsa o konunun detayı. Renk sırası sabit (grafik paleti), konu sayısı 5'i aşarsa
 * gerisi "Diğer". */
import { useTranslation } from "react-i18next"
import { cn } from "cn"

export type TopicBlock = {
  key: string
  label: string
  count: number
  meta?: string
  warn?: boolean
  onSelect?: () => void
}

const PALETTE = ["var(--chart-1)", "var(--chart-2)", "var(--chart-3)", "var(--chart-4)", "var(--chart-5)"]
const DARK_TEXT = new Set([2, 3]) // açık renkli kutularda koyu yazı (kontrast)

export function TopicBlocks({ blocks, label }: { blocks: TopicBlock[]; label: string }) {
  const { t } = useTranslation()
  const top = blocks.slice(0, 5)
  const rest = blocks.slice(5)
  const all = rest.length
    ? [
        ...top,
        {
          key: "_other",
          label: t("Diğer {{count}} konu", { count: rest.length }),
          count: rest.reduce((s, b) => s + b.count, 0),
        },
      ]
    : top
  const max = Math.max(1, ...all.map((b) => b.count))
  return (
    <ul aria-label={label} className="flex min-h-48 flex-wrap gap-1.5">
      {all.map((b, i) => {
        const other = b.key === "_other"
        const style = {
          flex: `${Math.max(b.count, max * 0.12)} 1 ${Math.max(7, (b.count / max) * 16)}rem`,
          background: other ? "var(--muted-foreground)" : PALETTE[i % PALETTE.length],
        }
        const inner = (
          <>
            <span className="line-clamp-2 text-left text-sm font-semibold">{b.label}</span>
            <span className="text-xs opacity-90">
              {("meta" in b && b.meta) || t("{{count}} soru", { count: b.count })}
              {"warn" in b && b.warn && <span className="sr-only"> {t("dikkat")}</span>}
            </span>
          </>
        )
        const box = cn(
          "flex min-h-24 flex-col justify-end gap-0.5 rounded-xl p-3",
          !other && DARK_TEXT.has(i) ? "text-on-light" : "text-on-media",
          "warn" in b && b.warn && "ring-3 ring-warning ring-inset"
        )
        return (
          <li key={b.key} className="flex" style={style}>
            {"onSelect" in b && b.onSelect ? (
              <button
                type="button"
                onClick={b.onSelect}
                className={cn(
                  box,
                  "flex-1 outline-none hover:brightness-105 focus-visible:ring-3 focus-visible:ring-ring"
                )}
              >
                {inner}
              </button>
            ) : (
              <div className={cn(box, "flex-1")}>{inner}</div>
            )}
          </li>
        )
      })}
    </ul>
  )
}
