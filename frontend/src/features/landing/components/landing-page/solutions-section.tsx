/** Karşılama: marketplace — sektöre göre hazır çözümler (yol haritasında, "Yakında"). */
import { CheckIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { AvailabilityBadge } from "./availability"
import { SOLUTION_POINTS, SOLUTIONS } from "./content"
import { SectionHead } from "./section-head"

export function SolutionsSection() {
  const { t } = useTranslation()
  return (
    <section id="solutions" aria-labelledby="solutions-title" className="scroll-mt-20 border-t bg-secondary/30">
      <div className="mx-auto flex max-w-6xl flex-col gap-10 px-4 py-16 sm:px-6 lg:py-20">
        <div className="flex flex-col gap-3">
          <AvailabilityBadge soon className="self-start" />
          <SectionHead
            eyebrow={t("Marketplace")}
            id="solutions-title"
            title={t("Sektörünüze hazır çözümler")}
            body={t(
              "İş ortaklarımızın geliştirdiği, sektöre özel hazır agent'lar tek vitrinde. Sıfırdan kurmadan seçin, kendi verinizle çalıştırın."
            )}
          />
        </div>
        <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {SOLUTIONS.map((s) => (
            <li key={s.name} className="flex flex-col gap-1 rounded-xl border bg-card p-5 shadow-xs">
              <span className="font-mono text-[11px] tracking-widest text-muted-foreground uppercase">
                {t(s.sector)}
              </span>
              <span className="text-[15px] font-semibold">{t(s.name)}</span>
            </li>
          ))}
        </ul>
        <ul className="grid gap-4 sm:grid-cols-3">
          {SOLUTION_POINTS.map((p) => (
            <li key={p.title} className="flex gap-3">
              <CheckIcon aria-hidden className="mt-0.5 size-4 shrink-0 text-primary" />
              <span className="flex flex-col gap-0.5">
                <span className="text-[15px] font-semibold">{t(p.title)}</span>
                <span className="text-sm text-muted-foreground">{t(p.body)}</span>
              </span>
            </li>
          ))}
        </ul>
      </div>
    </section>
  )
}
