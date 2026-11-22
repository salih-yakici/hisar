// YAMA(TL izni: docs/denetim/2026-11-23-yama-izni-dz2-izin-listesi.md): S12 izin listesi (ADR-094 ek 2, §15.34) — dosya
// birden çok bileşen dışa aktarır; DZ5 adım 11 kaynak ad kalıbına böler, en geç 2027-01-31.
import { useRef } from "react"
import { CheckIcon } from "lucide-react"
import { motion, useReducedMotion, useScroll, useTransform } from "motion/react"
import type { MotionValue } from "motion/react"
import { useTranslation } from "react-i18next"

import { MARKET, PROMISES, VALUES, VISION } from "../landing-page/content"
import { EASE, Eyebrow, Reveal, Section, SectionHead } from "./kit"

/** Vizyon: kaydırdıkça kelime kelime aydınlanan cümle (Motion useScroll) ve ışık hattında üç söz. */
function Word({ word, i, n, progress }: { word: string; i: number; n: number; progress: MotionValue<number> }) {
  const opacity = useTransform(progress, [i / n, (i + 1) / n], [0.22, 1])
  return <motion.span style={{ opacity }}>{word} </motion.span>
}

export function VisionSection() {
  const { t } = useTranslation()
  const reduce = useReducedMotion()
  const ref = useRef<HTMLParagraphElement>(null)
  const { scrollYProgress } = useScroll({ target: ref, offset: ["start 0.85", "end 0.45"] })
  const words = t(VISION).split(" ")
  return (
    <Section labelledBy="vision-title" className="pt-16 lg:pt-20">
      <div aria-hidden className="lp-glow top-0 -left-40 h-[380px] w-[560px] bg-[rgb(94_234_212/0.08)]" />
      <Eyebrow>
        <span id="vision-title">{t("Vizyon")}</span>
      </Eyebrow>
      <p
        ref={ref}
        className="mt-6 max-w-[1060px] text-[clamp(32px,4.2vw,60px)] leading-[1.12] font-normal tracking-[-0.025em]"
      >
        {reduce
          ? t(VISION)
          : words.map((w, i) => <Word key={i} word={w} i={i} n={words.length} progress={scrollYProgress} />)}
      </p>
      <ol className="lp-rail mt-16 grid-cols-1 md:grid-cols-3">
        {PROMISES.map((p, i) => (
          <motion.li
            key={p.title}
            className="relative flex flex-col gap-2.5"
            initial={reduce ? false : { opacity: 0, y: 20 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true, margin: "-60px" }}
            transition={{ duration: 0.7, delay: i * 0.15, ease: EASE }}
          >
            <span aria-hidden className="lp-rail-dot" />
            <span className="font-mono text-[12.5px] text-[var(--iris)]">0{i + 1}</span>
            <h3 className="text-[22px] font-medium tracking-[-0.01em]">{t(p.title)}</h3>
            <p className="max-w-[340px] text-[15px] leading-relaxed text-[#aeb2c2]">{t(p.body)}</p>
          </motion.li>
        ))}
      </ol>
    </Section>
  )
}

/** Parça değil, platform: solda birbirinden kopuk süzülen parçalar; sağda tek blok halinde Fabreon. */
export function PlatformSection() {
  const { t } = useTranslation()
  const drift = ["lp-drift-1 left-[8%] top-[24%]", "lp-drift-2 left-[46%] top-[40%]", "lp-drift-3 left-[14%] top-[57%]"]
  return (
    <Section id="platform" labelledBy="platform-title">
      <SectionHead
        eyebrow={t("Ayırt edici değer")}
        id="platform-title"
        title={t("Parça değil, AI Native Bulut platform")}
        lead={t("Kurum yalnızca ihtiyacı olan servisleri seçer ve günler içinde kullanmaya başlar.")}
      />
      <div className="mt-14 grid gap-6 lg:grid-cols-2">
        <Reveal className="relative min-h-[340px] rounded-3xl border border-dashed border-white/12">
          <h3 className="absolute top-5 left-6 text-[12.5px] tracking-[0.1em] text-[#8d91a3] uppercase">
            {t("Piyasada genelde")}
          </h3>
          <ul>
            {MARKET.map((m, i) => (
              <li key={m} className={`lp-piece ${drift[i]}`}>
                {t(m)}
              </li>
            ))}
          </ul>
          <p className="absolute right-6 bottom-5 left-6 text-sm leading-relaxed text-[#8d91a3]">
            {t("Parça satılır. Veri, agent, güvenlik ve entegrasyonu kurum kendisi kurar; aylar sürer.")}
          </p>
        </Reveal>
        <Reveal className="lp-gb" delay={0.15}>
          <div className="in flex flex-col gap-5 bg-[radial-gradient(420px_220px_at_80%_0%,rgb(139_92_246/0.18),transparent_70%)] p-6">
            <h3 className="text-[12.5px] tracking-[0.1em] text-[var(--iris)] uppercase">
              {t("Fabreon: GPU'dan agent'a hepsi bir arada")}
            </h3>
            <ul className="grid gap-0.5 overflow-hidden rounded-2xl sm:grid-cols-2">
              {VALUES.map((v) => (
                <li key={v.title} className="flex flex-col gap-1.5 bg-white/[0.04] p-[18px]">
                  <span className="flex items-center gap-2 text-[15.5px] font-medium">
                    <CheckIcon aria-hidden className="size-4 text-[var(--iris)]" />
                    {t(v.title)}
                  </span>
                  <span className="text-[13.5px] leading-normal text-[#aeb2c2]">{t(v.body)}</span>
                </li>
              ))}
            </ul>
          </div>
        </Reveal>
      </div>
    </Section>
  )
}
