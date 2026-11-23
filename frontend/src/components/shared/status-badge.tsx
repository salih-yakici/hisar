import { cn } from "cn"

/**
 * DNA › Rozetler: metin + ince kenarlık + açık dolgu, pill; metin dolgunun koyu tonu.
 * Durum renkleri yalnızca durum için (yeşil hazır/etkin, sarı işleniyor, kırmızı hata).
 */
const TONES = {
  success: "border-success/30 bg-success/10 text-success",
  warning: "border-warning/30 bg-warning/10 text-warning",
  danger: "border-destructive/30 bg-destructive/10 text-destructive",
  neutral: "border-border bg-secondary text-muted-foreground",
} as const

/** Rozet tonu: ton haritaları bu tipi kullanır (yeniden bildirilmez). */
export type StatusTone = keyof typeof TONES

export function StatusBadge({ tone, children }: { tone: StatusTone; children: React.ReactNode }) {
  return (
    <span
      className={cn("inline-flex h-5 items-center rounded-full border px-2 text-xs whitespace-nowrap", TONES[tone])}
    >
      {children}
    </span>
  )
}
