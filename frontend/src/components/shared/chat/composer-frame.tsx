/** Yazma alanının kabı. Sohbet ekranında (`framed`) çerçeve, odak halkası ve sınır aşımı rengi içteki kutuda; kutunun
 * altındaki satırda seçimler ("kiminle", düşünme; projede proje çipi) ve sağda saklama notlarının "i" simgesi (GDS).
 * Öteki yüzeylerde (Dene, koleksiyon sohbeti) çerçeve yok, not düğmesi yazılı. */
import type { ReactNode } from "react"
import { cn } from "cn"

import { StorageNotice } from "./storage-notice"

export function ComposerFrame({
  framed,
  over,
  tools,
  notes,
  children,
}: {
  framed: boolean
  /** İleti sınırı aşıldı: kutu kırmızı çerçeveli */
  over: boolean
  tools?: ReactNode
  notes: readonly string[]
  children: ReactNode
}) {
  if (!framed) {
    return (
      <>
        {children}
        <StorageNotice notes={notes} />
      </>
    )
  }
  return (
    <>
      <div
        className={cn(
          "flex flex-col gap-2 rounded-2xl border bg-card p-3 shadow-sm focus-within:ring-2 focus-within:ring-ring/50",
          over && "border-destructive focus-within:ring-destructive/20"
        )}
      >
        {children}
      </div>
      {/* Not yoksa da satır kalır; seçimler kalan yeri alır ve daralır, "i" hep sağda */}
      <div className="flex items-start gap-1">
        <div className="flex min-w-0 flex-1 items-start gap-1">{tools}</div>
        <StorageNotice notes={notes} iconOnly />
      </div>
    </>
  )
}
