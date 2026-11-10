import { ArrowRightIcon, LayersIcon } from "lucide-react"
import { motion, useReducedMotion } from "motion/react"
import type { Variants } from "motion/react"
import { useTranslation } from "react-i18next"

import { Button } from "@/components/ui/button"
import { k } from "@/lib/i18n"
import { SlabStack, SlabTags } from "./slab-stack"
import { LightBeams, TurkiyeMap } from "./turkiye-map"

/** Karşılama hero'su (ADR-090): solda "Silikondan otonom agent'a, Türkiye'de." ve platformun servisleri; sağda
 * katmanlı levha yığını, altında nokta Türkiye haritası ve ondan yükselen ışık. Giriş akışı Motion ile bir kez oynar
 * (başlık satırları kendi maskesinden sırayla yükselir; metin, düğmeler, çipler arkasından); azaltılmış harekette
 * akış yok, sahne durağan. */
const LINES = [k("Silikondan"), k("otonom agent'a,"), k("Türkiye'de.")]
const CHIPS = ["Model Hub", "Inference API", "RAGaaS", k("Agent Harness"), k("Otonom görevler"), k("Sesli agent")]
const TAGS = [k("Silikon · GPU"), k("Model Hub"), k("Kurum bilgisi · RAG"), k("Agent'lar · ses")]

const EASE = [0.2, 0.7, 0.2, 1] as const
const column: Variants = { show: { transition: { staggerChildren: 0.12, delayChildren: 0.1 } } }
const rise: Variants = {
  hidden: { opacity: 0, y: 14 },
  show: { opacity: 1, y: 0, transition: { duration: 0.8, ease: EASE } },
}
const line: Variants = { hidden: { y: "105%" }, show: { y: 0, transition: { duration: 0.9, ease: EASE } } }

export function Hero({ signup }: { signup: string }) {
  const { t } = useTranslation()
  const reduce = useReducedMotion()
  return (
    <section aria-labelledby="hero-title" className="relative overflow-hidden">
      <div aria-hidden className="lp-grid pointer-events-none absolute inset-0" />
      <div className="relative mx-auto flex max-w-[1320px] flex-wrap items-center gap-6 px-4 pt-8 pb-6 sm:px-8 lg:px-14 lg:pt-12">
        <motion.div
          className="relative z-10 flex min-w-0 flex-[1_1_460px] flex-col gap-7"
          variants={column}
          initial={reduce ? false : "hidden"}
          animate="show"
        >
          <motion.span
            variants={rise}
            className="lp-glass inline-flex h-[34px] items-center gap-2.5 self-start rounded-full pr-3.5 pl-1.5 text-[13px] text-[#d5d7e0]"
          >
            <span className="inline-flex h-6 items-center rounded-full bg-[var(--iris)] px-2.5 text-xs font-semibold text-[#14161f]">
              TR
            </span>
            {t("Bulutpark veri merkezinde, Türkiye'de")}
          </motion.span>
          <h1
            id="hero-title"
            className="m-0 text-[clamp(42px,5.4vw,76px)] leading-[1.08] font-normal tracking-[-0.025em]"
          >
            {LINES.map((l) => (
              <span key={l} className="block overflow-hidden pb-[0.08em]">
                <motion.span variants={line} className="lp-headline block whitespace-nowrap">
                  {t(l)}
                </motion.span>
              </span>
            ))}
          </h1>
          <motion.p
            variants={rise}
            className="m-0 max-w-[520px] text-[clamp(16px,1.35vw,19px)] leading-relaxed text-[#c3c6d3]"
          >
            {t(
              "GPU'dan hazır modellere, kurum bilgisiyle konuşan aramadan otonom ve sesli agent'lara kadar her katman tek platformda, Türkiye'deki veri merkezimizde. Veriniz binadan çıkmaz, işletmesi bizde."
            )}
          </motion.p>
          <motion.div variants={rise} className="flex flex-wrap gap-3.5">
            <Button
              asChild
              size="lg"
              className="h-[54px] rounded-full px-7 text-base shadow-[0_8px_30px_-10px_rgb(16_91_255/0.8)] hover:shadow-[0_10px_40px_-8px_rgb(16_91_255/0.75)]"
            >
              <a href={signup}>
                {t("Başvur")} <ArrowRightIcon aria-hidden className="size-[18px]" />
              </a>
            </Button>
            <a
              href="#platform"
              className="lp-glass inline-flex h-[54px] items-center gap-3 rounded-full pr-6 pl-2.5 text-base font-medium transition-[background-color] duration-150 outline-none hover:bg-white/10 focus-visible:ring-3 focus-visible:ring-ring/50"
            >
              <span className="inline-flex size-9 items-center justify-center rounded-full border border-[color-mix(in_oklab,var(--iris)_55%,transparent)] bg-[color-mix(in_oklab,var(--iris)_22%,transparent)]">
                <LayersIcon aria-hidden className="size-4 text-[var(--iris)]" />
              </span>
              {t("Platformu keşfet")}
            </a>
          </motion.div>
          <motion.div variants={rise} className="mt-2 flex flex-col gap-3">
            <span className="text-xs tracking-[0.08em] text-[#a7abbb] uppercase">
              {t("Tek platform, tek API, tek fatura")}
            </span>
            <ul className="m-0 flex max-w-[560px] list-none flex-wrap gap-2 p-0">
              {CHIPS.map((c) => (
                <li
                  key={c}
                  className="lp-glass inline-flex h-[34px] items-center rounded-full px-3.5 text-[13.5px] text-[#e3e5ec]"
                >
                  {t(c)}
                </li>
              ))}
            </ul>
          </motion.div>
        </motion.div>

        <motion.figure
          className="relative m-0 min-w-0 flex-[1_1_520px] pb-[9%]"
          aria-label={t(
            "Hisar platform katmanları, alttan üste: silikon ve GPU, Model Hub, kurum bilgisi ve RAG, otonom ve sesli agent'lar; en altta Türkiye haritası"
          )}
          initial={reduce ? false : { opacity: 0, scale: 0.96 }}
          animate={{ opacity: 1, scale: 1 }}
          transition={{ duration: 1.2, delay: 0.2, ease: EASE }}
        >
          <div className="hx-box" aria-hidden>
            <TurkiyeMap />
            <LightBeams />
            <SlabStack />
            <SlabTags labels={TAGS.map((l) => t(l))} />
          </div>
        </motion.figure>
      </div>
    </section>
  )
}
