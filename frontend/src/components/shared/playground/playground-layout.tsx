/** Playground düzeni (docs/10): üstte asistan çubuğu, ortada sohbet, yanda çalışma paneli; ayarlar çekmecede. */
import type { ReactNode } from "react"
import { SlidersHorizontalIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { Button } from "@/components/ui/button"
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle, SheetTrigger } from "@/components/ui/sheet"

export function PlaygroundLayout({
  settings,
  picker,
  art,
  badges,
  code,
  panel,
  children,
}: {
  settings: ReactNode
  picker: ReactNode
  art: ReactNode
  badges: ReactNode
  code: ReactNode
  panel: ReactNode
  children: ReactNode
}) {
  const { t } = useTranslation()
  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center gap-3 rounded-xl border bg-card p-3 shadow-xs">
        {art}
        <div className="min-w-48 flex-1 sm:max-w-80">{picker}</div>
        <div className="flex flex-1 flex-wrap items-center gap-1.5">{badges}</div>
        <div className="flex flex-wrap items-center gap-2">
          <Sheet>
            <SheetTrigger asChild>
              <Button type="button" variant="outline">
                <SlidersHorizontalIcon aria-hidden /> {t("Ayarlar")}
              </Button>
            </SheetTrigger>
            <SheetContent side="right" className="overflow-y-auto">
              <SheetHeader>
                <SheetTitle>{t("Ayarlar")}</SheetTitle>
                <SheetDescription>
                  {t("Buradaki değişiklikler kaydedilmez; yalnızca bu denemede geçerli.")}
                </SheetDescription>
              </SheetHeader>
              <div className="flex flex-col gap-5 px-4 pb-6">{settings}</div>
            </SheetContent>
          </Sheet>
          {code}
        </div>
      </div>
      <div className="grid grid-cols-[minmax(0,1fr)] items-start gap-4 lg:grid-cols-[minmax(0,1fr)_360px]">
        <section
          aria-label={t("Sohbet")}
          className="flex min-w-0 flex-col gap-5 rounded-xl border bg-card p-5 shadow-xs sm:p-6"
        >
          {children}
        </section>
        {panel}
      </div>
    </div>
  )
}
