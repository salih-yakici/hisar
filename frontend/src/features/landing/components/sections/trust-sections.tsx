import { ArrowRightIcon } from "lucide-react"
import { motion, useReducedMotion } from "motion/react"
import { useTranslation } from "react-i18next"

import { FAQ, SOLUTIONS, SOLUTION_POINTS } from "@/features/landing/content"
import { EASE, Reveal, Section, SectionHead, SoonBadge } from "@/features/landing/components/sections/kit-parts"

/** Marketplace: sektör kartları görünüme girince yelpaze gibi açılır (Motion); kart ışıltısı `--lp-fan-<n>`. */
export function SolutionsSection() {
  const { t } = useTranslation()
  const reduce = useReducedMotion()
  return (
    <Section id="solutions" labelledBy="solutions-title" className="lp-tone-violet">
      <div className="flex flex-wrap items-center gap-12">
        <div className="min-w-0 flex-[1_1_380px]">
          <SectionHead
            eyebrow={t("Marketplace")}
            badge={<SoonBadge soon />}
            id="solutions-title"
            title={t("Sektörünüze hazır çözümler")}
            lead={t(
              "İş ortaklarımızın geliştirdiği, sektöre özel hazır agent'lar tek vitrinde. Sıfırdan kurmadan seçin, kendi verinizle çalıştırın."
            )}
          />
          <ul className="mt-7 flex flex-col gap-2.5">
            {SOLUTION_POINTS.map((p) => (
              <li key={p.title} className="flex gap-3 text-[14.5px]">
                <span aria-hidden className="mt-[11px] h-px w-[18px] shrink-0 bg-[var(--iris)]" />
                <span>
                  <b className="font-medium">{t(p.title)}</b> <span className="text-(--lp-ink-8)">· {t(p.body)}</span>
                </span>
              </li>
            ))}
          </ul>
        </div>
        <ul className="relative h-[380px] min-w-0 flex-[1_1_480px]">
          {SOLUTIONS.map((s, n) => (
            <motion.li
              key={s.sector}
              className="lp-card-drop absolute bottom-5 left-1/2 -ml-[105px] flex h-[260px] w-[210px] origin-[50%_120%] flex-col gap-2.5 rounded-[22px] border border-white/15 p-[22px]"
              style={{ background: `linear-gradient(165deg, var(--lp-fan-${n}), var(--lp-fan-base) 55%)` }}
              initial={reduce ? { rotate: -25 + n * 10, opacity: 1 } : { rotate: 0, opacity: 0 }}
              whileInView={{ rotate: -25 + n * 10, opacity: 1 }}
              viewport={{ once: true, margin: "-80px" }}
              transition={{ duration: 0.9, delay: n * 0.07, ease: EASE }}
            >
              <span className="text-[11.5px] tracking-[0.1em] text-white/85 uppercase">{t(s.sector)}</span>
              <span className="mt-auto text-lg leading-snug font-medium">{t(s.name)}</span>
            </motion.li>
          ))}
        </ul>
      </div>
    </Section>
  )
}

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
