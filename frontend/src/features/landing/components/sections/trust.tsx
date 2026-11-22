// YAMA(TL izni: docs/denetim/2026-11-23-yama-izni-dz2-izin-listesi.md): S12 izin listesi (ADR-094 ek 2, §15.34) — dosya
// birden çok bileşen dışa aktarır; DZ5 adım 11 kaynak ad kalıbına böler, en geç 2027-01-31.
import { cn } from "cn"
import { ArrowRightIcon } from "lucide-react"
import { motion, useReducedMotion } from "motion/react"
import { useTranslation } from "react-i18next"

import { FAQ, SECURITY, SOLUTIONS, SOLUTION_POINTS } from "../landing-page/content"
import { EASE, Eyebrow, Reveal, Section, SectionHead, SoonBadge } from "./kit"

/** Marketplace: sektör kartları görünüme girince yelpaze gibi açılır (Motion). */
const FAN_GLOW = [
  "rgb(94 234 212 / 0.35)",
  "rgb(110 200 230 / 0.32)",
  "rgb(124 160 240 / 0.32)",
  "rgb(139 120 246 / 0.34)",
  "rgb(150 100 240 / 0.34)",
  "rgb(94 234 212 / 0.3)",
]

export function SolutionsSection() {
  const { t } = useTranslation()
  const reduce = useReducedMotion()
  return (
    <Section id="solutions" labelledBy="solutions-title">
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
                  <b className="font-medium">{t(p.title)}</b> <span className="text-[#9ea2b4]">· {t(p.body)}</span>
                </span>
              </li>
            ))}
          </ul>
        </div>
        <ul className="relative h-[380px] min-w-0 flex-[1_1_480px]">
          {SOLUTIONS.map((s, n) => (
            <motion.li
              key={s.sector}
              className="absolute bottom-5 left-1/2 -ml-[105px] flex h-[260px] w-[210px] origin-[50%_120%] flex-col gap-2.5 rounded-[22px] border border-white/15 p-[22px] shadow-[0_20px_40px_-20px_rgb(0_0_0/0.8)]"
              style={{ background: `linear-gradient(165deg, ${FAN_GLOW[n]}, rgb(37 40 54 / 0.96) 55%)` }}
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

/** Güvenlik: kale halkaları — ortada veri, her halka bir kilit; dört güvence köşelerde (mobilde altta liste). */
export function SecuritySection() {
  const { t } = useTranslation()
  const corner = [
    "lg:top-[4%] lg:left-0",
    "lg:top-[4%] lg:right-0 lg:items-end lg:text-right",
    "lg:bottom-[4%] lg:left-0",
    "lg:bottom-[4%] lg:right-0 lg:items-end lg:text-right",
  ]
  return (
    <Section id="security" labelledBy="security-title">
      <Eyebrow>
        <span id="security-title">{t("Güvenlik ve KVKK")}</span>
      </Eyebrow>
      <div className="relative mt-10 lg:min-h-[560px]">
        <Reveal className="relative mx-auto aspect-square w-[min(560px,90%)] lg:absolute lg:top-1/2 lg:left-1/2 lg:-translate-1/2">
          <div aria-hidden className="absolute inset-0">
            <span className="lp-ring inset-0 border border-white/10" />
            <span className="lp-ring inset-[12%] border border-[rgb(124_242_222/0.22)]" />
            <span className="lp-ring lp-spin-slow inset-[24%] border border-dashed border-[rgb(139_92_246/0.4)]" />
            <span className="lp-ring inset-[36%] border border-[rgb(124_242_222/0.4)]" />
            <span className="lp-ring inset-[42%] bg-[radial-gradient(circle_at_35%_30%,#9ff5e8,#5eead4_40%,#8b5cf6)] shadow-[0_0_60px_rgb(94_234_212/0.55)]" />
            <span className="lp-ring lp-ping inset-[42%] border-2 border-[var(--iris)]" />
            <span className="absolute top-1/2 left-1/2 -translate-1/2 text-[13px] font-semibold text-[#14161f]">
              {t("Veri")}
            </span>
          </div>
        </Reveal>
        <ul className="mt-10 grid gap-8 sm:grid-cols-2 lg:mt-0 lg:block">
          {SECURITY.map((s, i) => (
            <Reveal
              as="li"
              key={s.title}
              delay={0.15 + i * 0.1}
              className={cn("flex max-w-[260px] flex-col gap-1.5 lg:absolute", corner[i])}
            >
              <h3 className="text-base font-medium">{t(s.title)}</h3>
              <p className="text-[13.5px] leading-relaxed text-[#aeb2c2]">{t(s.body)}</p>
            </Reveal>
          ))}
        </ul>
      </div>
    </Section>
  )
}

export function FaqSection() {
  const { t } = useTranslation()
  return (
    <Section id="faq" labelledBy="faq-title">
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
                  className="inline-flex size-[30px] shrink-0 items-center justify-center rounded-full bg-linear-135 from-[rgb(94_234_212/0.2)] to-[rgb(139_92_246/0.2)] text-[17px] text-[var(--iris)] transition-[rotate] duration-150 group-open:rotate-45"
                >
                  +
                </span>
              </summary>
              <p className="mt-3 max-w-[640px] text-[15px] leading-relaxed text-[#aeb2c2]">{t(f.a)}</p>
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
    <Section labelledBy="last-title" className="pt-6 lg:pt-6">
      <Reveal className="relative flex flex-col items-center gap-[18px] overflow-hidden rounded-[32px] border border-white/10 bg-[radial-gradient(800px_380px_at_50%_130%,rgb(16_91_255/0.4),transparent_70%)] px-6 py-14 text-center lg:py-24">
        <div
          aria-hidden
          className="absolute inset-0 bg-[radial-gradient(circle,rgb(124_242_222/0.55)_1.2px,transparent_1.6px)] [mask-image:radial-gradient(60%_55%_at_50%_60%,#000,transparent)] bg-[length:18px_18px] opacity-50"
        />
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
