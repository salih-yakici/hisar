/** Karşılama: fiyatlandırma ve partner programı. */
import { cn } from "cn"
import { CheckIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { Button } from "@/components/ui/button"
import { AvailabilityBadge } from "./availability"
import { PARTNER_STEPS, PARTNER_WINS, PRICING, PRICING_EXTRAS } from "./content"
import { SectionHead } from "./section-head"

export function PricingSection({ signup }: { signup: string }) {
  const { t } = useTranslation()
  return (
    <section id="fiyat" aria-labelledby="fiyat-baslik" className="scroll-mt-20 border-t bg-secondary/30">
      <div className="mx-auto flex max-w-6xl flex-col gap-10 px-4 py-16 sm:px-6 lg:py-20">
        <SectionHead
          eyebrow={t("Fiyatlandırma")}
          id="fiyat-baslik"
          title={t("Kullandıkça öde ile başla, ihtiyaca göre büyü")}
        />
        <ol className="grid gap-4 md:grid-cols-3">
          {PRICING.map((p) => (
            <li
              key={p.title}
              className={cn(
                "flex flex-col gap-3 rounded-xl border bg-card p-6 shadow-xs",
                p.n === "2" && "border-primary/40 shadow-md"
              )}
            >
              <div className="flex items-center justify-between gap-2">
                <span className="font-mono text-[11px] tracking-widest text-muted-foreground uppercase">
                  {p.n === "1" ? t("Giriş") : p.n === "2" ? t("Kurumsal") : t("Ölçek")}
                </span>
                <AvailabilityBadge soon={p.soon} />
              </div>
              <h3 className="text-lg font-semibold">{t(p.title)}</h3>
              <p className="text-sm text-muted-foreground">{t(p.body)}</p>
              <span className="mt-auto pt-2 text-sm font-medium text-primary">{t(p.unit)}</span>
            </li>
          ))}
        </ol>
        <div className="flex flex-col gap-4 rounded-xl border bg-card p-5 shadow-xs sm:flex-row sm:items-center sm:justify-between">
          <ul className="flex flex-col gap-2">
            {PRICING_EXTRAS.map((e) => (
              <li key={e.title} className="flex flex-wrap items-center gap-2 text-sm">
                <CheckIcon aria-hidden className="size-4 text-primary" />
                {t(e.title)}
                <AvailabilityBadge soon={e.soon} onRequest={e.onRequest} />
              </li>
            ))}
          </ul>
          <Button asChild className="self-start sm:self-center">
            <a href={signup}>{t("Pilot için başvur")}</a>
          </Button>
        </div>
      </div>
    </section>
  )
}

export function PartnerSection() {
  const { t } = useTranslation()
  return (
    <section aria-labelledby="partner-baslik" className="border-t">
      <div className="mx-auto flex max-w-6xl flex-col gap-10 px-4 py-16 sm:px-6 lg:py-20">
        <div className="flex flex-col gap-3">
          <AvailabilityBadge soon className="self-start" />
          <SectionHead
            eyebrow={t("Partner ajan marketplace")}
            id="partner-baslik"
            title={t("Ajanları partnerlerimiz geliştirir, herkes kazanır")}
            body={t(
              "Ajanın sabit fiyatı yok; kurum ücretsiz ekler ve kullanır. Ajanın tükettiği kullanım geliri partnerle paylaşılır."
            )}
          />
        </div>
        <ol className="grid gap-3 sm:grid-cols-5">
          {PARTNER_STEPS.map((s, i) => (
            <li key={s.title} className="flex flex-col gap-1 rounded-xl border bg-card p-4 shadow-xs">
              <span className="font-mono text-xs font-semibold text-primary tabular-nums">{i + 1}</span>
              <span className="text-[15px] font-semibold">{t(s.title)}</span>
              <span className="text-[13px] text-muted-foreground">{t(s.body)}</span>
            </li>
          ))}
        </ol>
        <div className="grid gap-4 md:grid-cols-3">
          {PARTNER_WINS.map((w) => (
            <div key={w.who} className="flex flex-col gap-3 rounded-xl border bg-card p-5 shadow-xs">
              <h3 className="text-[15px] font-semibold">{t(w.who)}</h3>
              <ul className="flex flex-col gap-2">
                {w.items.map((it) => (
                  <li key={it} className="flex gap-2 text-sm text-muted-foreground">
                    <CheckIcon aria-hidden className="mt-0.5 size-4 shrink-0 text-primary" /> {t(it)}
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>
      </div>
    </section>
  )
}
