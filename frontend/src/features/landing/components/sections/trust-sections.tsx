import { ArrowRightIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { FAQ } from "@/features/landing/content"
import { Reveal, Section, SectionHead } from "@/features/landing/components/sections/kit-parts"

export function FaqSection() {
  const { t } = useTranslation()
  return (
    <Section id="faq" labelledBy="faq-title" className="lp-tone-teal">
      <div className="flex flex-wrap gap-12">
        <SectionHead
          eyebrow={t("SSS")}
          id="faq-title"
          title={t("Sık sorulanlar")}
          className="min-w-0 flex-[1_1_300px]"
        />
        <Reveal className="flex min-w-0 flex-[2_1_560px] flex-col" delay={0.1}>
          {FAQ.map((f) => (
            <details key={f.q} className="group border-b border-white/8 py-[22px]">
              <summary className="flex cursor-pointer list-none items-center justify-between gap-4 rounded-sm text-[17px] outline-none focus-visible:ring-3 focus-visible:ring-ring/50 [&::-webkit-details-marker]:hidden">
                {t(f.q)}
                <span
                  aria-hidden
                  className="inline-flex size-[30px] shrink-0 items-center justify-center rounded-full bg-linear-135 from-(--iris-1)/20 to-(--iris-2)/20 text-[17px] text-[var(--iris)] transition-[rotate] duration-150 group-open:rotate-45"
                >
                  +
                </span>
              </summary>
              <p className="mt-3 max-w-[640px] text-card-title leading-relaxed text-(--lp-ink-6)">{t(f.a)}</p>
            </details>
          ))}
        </Reveal>
      </div>
    </Section>
  )
}

export function ClosingSection({ signup }: { signup: string }) {
  const { t } = useTranslation()
  return (
    <Section labelledBy="last-title" className="lp-tone-violet pt-6 lg:pt-6">
      <Reveal className="lp-closing-glow relative flex flex-col items-center gap-[18px] overflow-hidden rounded-[32px] border border-white/10 px-6 py-14 text-center lg:py-24">
        <div aria-hidden className="lp-closing-dots absolute inset-0 opacity-50" />
        <h2 id="last-title" className="lp-h2 relative mt-0 text-center text-[clamp(34px,4.4vw,60px)]">
          {t("Aylar değil, günler içinde devrede")}
        </h2>
        <p className="lp-lead relative mt-0 text-center">
          {t("Pilot başvurun onaylanınca ilk asistanın aynı gün hazır.")}
        </p>
        <a href={signup} className="lp-cta relative mt-3 h-14 px-[30px] text-base">
          {t("Başla")} <ArrowRightIcon aria-hidden className="size-[18px]" />
        </a>
      </Reveal>
    </Section>
  )
}
