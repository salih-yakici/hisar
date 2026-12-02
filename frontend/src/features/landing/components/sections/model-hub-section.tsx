import { cn } from "cn"
import { motion, useReducedMotion } from "motion/react"
import { useTranslation } from "react-i18next"

import { LAYERS, MODEL_MODES } from "@/features/landing/content"
import { EASE, Reveal, Section, SectionHead, SoonBadge } from "@/features/landing/components/sections/kit-parts"

/** Model Hub: kullanım şekilleri ve platformun altı katmanı — ince levhalar görünüme girince alttan üste sırayla iner
 * (Motion), ardından ışık alttan yukarı tarar (CSS); Model Hub levhası parlak. */
function LayerStack() {
  const { t } = useTranslation()
  const reduce = useReducedMotion()
  const bottomUp = [...LAYERS].reverse()
  return (
    <figure
      className="relative mx-auto aspect-square w-full max-w-[560px]"
      aria-label={t("Platform katmanları, alttan üste: silikon, Model Hub, Inference, RAGaaS, çerçeve, agent'lar")}
    >
      <div aria-hidden className="lp-glow inset-1/4 bg-(--iris-2)/18" />
      {bottomUp.map((l, i) => (
        <motion.div
          key={l.n}
          aria-hidden
          className="lp-st-w"
          style={{ top: `${27 - i * 11}%` }}
          initial={reduce ? false : { opacity: 0, y: -36 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true, margin: "-80px" }}
          transition={{ duration: 0.9, delay: i * 0.18, ease: EASE }}
        >
          <div className={cn("lp-st-plate", l.hub && "hub")} style={{ animationDelay: `${-i * 0.6}s` }} />
          <span className="lp-st-tag">
            <span className={l.hub ? "text-white" : "text-(--lp-label)"}>
              {l.n} {t(l.title)}
            </span>
            <span className="hidden text-2xs tracking-[0.04em] text-subtle normal-case sm:inline">{t(l.note)}</span>
          </span>
        </motion.div>
      ))}
    </figure>
  )
}

export function ModelHubSection() {
  const { t } = useTranslation()
  return (
    <Section id="models" labelledBy="model-title" className="lp-tone-teal">
      <div className="flex flex-wrap items-center gap-12">
        <div className="flex min-w-0 flex-[1_1_420px] flex-col">
          <SectionHead
            eyebrow={t("Model Hub")}
            id="model-title"
            title={t("Bulutpark'ın GPU'su, Fabreon'un hazır modelleri")}
            lead={t(
              "LLM, STT ve TTS; embedding, reranker ve guardrail. Bulutpark GPU altyapısını sağlar, Fabreon onu kurumun hemen kullanabileceği modellere çevirir."
            )}
          />
          <Reveal delay={0.1}>
            <h3 className="sr-only">{t("Kullanım şekilleri")}</h3>
            <ul className="mt-8 flex max-w-[520px] flex-col gap-0.5 overflow-hidden rounded-[18px]">
              {MODEL_MODES.map((m, i) => (
                <li
                  key={m.title}
                  className={cn(
                    "grid grid-cols-[130px_minmax(0,1fr)] items-center gap-4 px-5 py-4",
                    i === 0 ? "bg-(--iris-1)/10" : "bg-white/[0.04]"
                  )}
                >
                  <span className="flex flex-col items-start gap-1.5">
                    <span className="text-[15.5px] font-medium">{t(m.title)}</span>
                    <SoonBadge soon={m.soon} onRequest={m.onRequest} />
                  </span>
                  <span className="text-sm leading-normal text-(--lp-ink-6)">{t(m.body)}</span>
                </li>
              ))}
            </ul>
            <p className="mt-5 max-w-[520px] text-[13.5px] leading-relaxed text-subtle">
              {t(
                "Frontier modeller varsayılan kapalıdır; kurum açarsa kişisel veri maskelenir, her çağrı kayda geçer."
              )}
            </p>
          </Reveal>
        </div>
        <div className="min-w-0 flex-[1_1_460px]">
          <LayerStack />
        </div>
      </div>
    </Section>
  )
}
