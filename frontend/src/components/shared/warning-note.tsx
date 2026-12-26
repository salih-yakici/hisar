import type { ReactNode } from "react"
import { TriangleAlertIcon } from "lucide-react"

/** Uyarı satırı: uyarı renginde simge ve kutu içinde metin (onay kartı ve sohbet hatası, CY2). */
export function WarningNote({ children }: { children: ReactNode }) {
  return (
    <div className="flex items-start gap-2 rounded-md border border-warning/30 bg-warning/10 px-3 py-2 text-sm">
      <TriangleAlertIcon aria-hidden className="mt-0.5 size-4 shrink-0 text-warning" />
      <p className="min-w-0 break-words">{children}</p>
    </div>
  )
}
