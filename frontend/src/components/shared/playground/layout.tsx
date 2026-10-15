/** Playground düzeni (docs/10, 1.10.5): solda ayarlar, sağda sohbet, "Kodu al" — asistan ve model sekmesi ortak. */
import type { ReactNode } from "react"
import { SlidersHorizontalIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

export function PlaygroundLayout({
  settings,
  title,
  art,
  badges,
  code,
  children,
}: {
  settings: ReactNode
  title: string
  art: ReactNode
  badges: ReactNode
  code: ReactNode
  children: ReactNode
}) {
  const { t } = useTranslation()
  return (
    <div className="grid grid-cols-[minmax(0,1fr)] gap-6 lg:grid-cols-[320px_minmax(0,1fr)]">
      <aside
        aria-label={t("Ayarlar")}
        className="flex min-w-0 flex-col gap-5 self-start rounded-xl border bg-card p-5 shadow-xs lg:sticky lg:top-20"
      >
        <h2 className="flex items-center gap-2 text-[15px] font-semibold">
          <SlidersHorizontalIcon aria-hidden className="size-4 text-muted-foreground" /> {t("Ayarlar")}
        </h2>
        {settings}
      </aside>
      <section
        aria-label={t("Sohbet")}
        className="flex min-w-0 flex-col gap-5 rounded-xl border bg-card p-5 shadow-xs sm:p-6"
      >
        <div className="flex flex-wrap items-center gap-3">
          {art}
          <div className="flex min-w-0 flex-1 flex-col gap-1">
            <h2 className="truncate text-base font-semibold">{title}</h2>
            <div className="flex flex-wrap items-center gap-1.5">{badges}</div>
          </div>
          {code}
        </div>
        {children}
      </section>
    </div>
  )
}
