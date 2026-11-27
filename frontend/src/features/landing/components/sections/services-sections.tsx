import type { ReactNode } from "react"
import { cn } from "cn"
import { motion, useReducedMotion } from "motion/react"
import { useTranslation } from "react-i18next"

import { FRAME_CAPABILITIES, ROADMAP, SERVICES } from "@/features/landing/content"
import type { ServiceViz } from "@/features/landing/content"
import { EASE, Section, SectionHead } from "@/features/landing/components/sections/kit-parts"

import "./frame-layer.css"

/** Servisler: yayındaki altı servis bento'da, her biri kendi canlı mini görseliyle; yol haritası kayan şeritte.
 * Görseller dekoratif (aria-hidden); anlamı başlık ve açıklama taşır. */
const WAVE = Array.from({ length: 28 }, (_, i) => ({
  h: 14 + 46 * Math.abs(Math.sin(i * 0.7) * Math.cos(i * 0.23)),
  d: -((i * 0.09) % 1.3),
}))

function ModelsViz() {
  const { t } = useTranslation()
  return (
    <div className="flex flex-wrap items-end gap-2.5">
      <span className="lp-pill">
        <b>LLM</b> {t("dil modeli")}
      </span>
      <span className="lp-pill">
        <b>STT</b> {t("sesten yazıya")}
      </span>
      <span className="lp-pill">
        <b>TTS</b> {t("yazıdan sese")}
      </span>
      {["Embedding", "Reranker", "Guardrail"].map((m) => (
        <span key={m} className="lp-pill plain">
          {m}
        </span>
      ))}
    </div>
  )
}

function InferenceViz() {
  const { t } = useTranslation()
  return (
    <div className="flex h-full flex-col justify-end gap-1.5 font-mono text-[12.5px] text-(--lp-ink-4)">
      <span className="text-(--lp-ink-9)">POST /v1/chat/completions</span>
      <span className="lp-type w-full">
        <span className="text-(--lp-label)">data:</span> {`{"delta":"${t("Yıllık izniniz 14 gün…")}"}`}
      </span>
    </div>
  )
}

function RagViz() {
  return (
    <div className="relative h-full min-h-[110px]">
      <div className="absolute bottom-0 left-0 flex h-[100px] w-[62%] flex-col gap-[7px] overflow-hidden rounded-[10px] border border-white/10 bg-white/[0.04] p-3">
        {[80, 92, 70, 86, 60].map((w, i) => (
          <span
            key={w}
            className={cn(
              "h-[5px] rounded-full",
              i === 2 ? "bg-linear-90 from-(--iris-1) to-(--iris-2)" : "bg-white/15"
            )}
            style={{ width: `${w}%` }}
          />
        ))}
        <span className="lp-scanline absolute inset-x-0 h-0.5 bg-[var(--iris)] shadow-[0_0_12px_var(--iris)]" />
      </div>
      <span className="lp-cite absolute right-[4%] bottom-[34px] inline-flex size-[34px] items-center justify-center rounded-[10px] bg-[var(--iris)] font-mono text-sm font-semibold text-(--lp-on-iris)">
        [1]
      </span>
    </div>
  )
}

function AgentsViz() {
  return (
    <svg viewBox="0 0 240 110" className="h-full w-full">
      <path
        className="lp-dash"
        d="M30 55 C 80 55, 80 20, 120 20 M30 55 C 80 55, 80 90, 120 90 M120 20 C 160 20, 170 55, 210 55 M120 90 C 160 90, 170 55, 210 55"
        fill="none"
        stroke="var(--iris)"
        strokeOpacity={0.7}
        strokeWidth={1.3}
        strokeDasharray="4 6"
      />
      <circle cx={30} cy={55} r={9} fill="var(--lp-node)" stroke="var(--iris)" strokeWidth={1.5} />
      <circle cx={120} cy={20} r={8} fill="var(--lp-node)" stroke="var(--iris-2)" strokeWidth={1.5} />
      <circle cx={120} cy={90} r={8} fill="var(--lp-node)" stroke="var(--iris-2)" strokeWidth={1.5} />
      <circle className="lp-pulse" cx={210} cy={55} r={11} fill="var(--iris)" />
    </svg>
  )
}

function VoiceViz() {
  return (
    <div className="flex h-full items-center justify-center gap-1">
      {WAVE.map((b, i) => (
        <span
          key={i}
          className="lp-eq w-1 rounded-full bg-linear-0 from-(--iris-1) to-(--iris-2)"
          style={{ height: `${b.h.toFixed(0)}px`, animationDelay: `${b.d.toFixed(2)}s` }}
        />
      ))}
    </div>
  )
}

/** Çerçeve katmanı (CK): beş servis çipini saran çerçeve, kenarında dolaşan ışık; yetenekler kenara oturan rozetler
 * (üstte dört, altta üç). Çip adları servis listesinden. */
function FrameViz() {
  const { t } = useTranslation()
  const badges = (list: string[], edge: "top" | "bottom") => (
    <div className={cn("lp-frame-badges", edge)}>
      {list.map((c) => (
        <span key={c} className="lp-frame-badge">
          {t(c)}
        </span>
      ))}
    </div>
  )
  return (
    <div className="lp-frame">
      <span className="lp-frame-edge" />
      {badges(FRAME_CAPABILITIES.slice(0, 4), "top")}
      <div className="lp-frame-chips">
        {SERVICES.filter((s) => s.viz !== "frame").map((s) => (
          <span key={s.viz} className="lp-pill plain">
            {t(s.title)}
          </span>
        ))}
      </div>
      {badges(FRAME_CAPABILITIES.slice(4), "bottom")}
    </div>
  )
}

const VIZ: Record<ServiceViz, () => ReactNode> = {
  models: ModelsViz,
  inference: InferenceViz,
  rag: RagViz,
  agents: AgentsViz,
  voice: VoiceViz,
  frame: FrameViz,
}

export function ServicesSection() {
  const { t } = useTranslation()
  const reduce = useReducedMotion()
  const roadmap = [...ROADMAP, ...ROADMAP]
  return (
    <Section id="services" labelledBy="services-title" className="lp-tone-navy">
      <div aria-hidden className="lp-glow top-32 -right-52 h-[440px] w-[640px] bg-(--iris-2)/10" />
      <SectionHead
        eyebrow={t("Yapı taşları")}
        id="services-title"
        title={t("İhtiyacınız olan servisi seçin, hemen kullanın")}
        lead={t("Her yapı taşı tek başına çalışır, birlikte daha güçlüdür: tek anahtar, tek adres, tek fatura.")}
      />
      <ul className="mt-14 grid auto-rows-[minmax(250px,auto)] gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {SERVICES.map((s, i) => {
          const Viz = VIZ[s.viz]
          // Çerçeve kartı ≥1024 px'te iki sütun: görsel solda, metin sağda (CK, K2); DOM sırası aynı (okuma sırası)
          const frame = s.viz === "frame"
          return (
            <motion.li
              key={s.viz}
              className={cn(
                "lp-tile min-w-0",
                s.viz === "models" && "sm:col-span-2",
                frame && "sm:col-span-2 lg:col-span-3 lg:grid lg:grid-cols-3 lg:grid-rows-2 lg:gap-x-10"
              )}
              initial={reduce ? false : { opacity: 0, y: 24 }}
              whileInView={{ opacity: 1, y: 0 }}
              viewport={{ once: true, margin: "-60px" }}
              transition={{ duration: 0.7, delay: (i % 3) * 0.1, ease: EASE }}
            >
              <h3 className={cn("text-[19px] font-medium", frame && "lg:col-start-3 lg:self-end")}>{t(s.title)}</h3>
              <p
                className={cn(
                  "max-w-[340px] text-sm leading-normal text-(--lp-ink-6)",
                  frame && "lg:col-start-3 lg:row-start-2 lg:mt-2.5 lg:self-start"
                )}
              >
                {t(s.body)}
              </p>
              <div
                aria-hidden
                className={cn(
                  "relative mt-1.5 min-h-[120px] flex-1",
                  frame && "lg:col-span-2 lg:col-start-1 lg:row-span-2 lg:row-start-1 lg:mt-0"
                )}
              >
                <Viz />
              </div>
            </motion.li>
          )
        })}
      </ul>
      <div className="lp-mask-x mt-7 overflow-hidden rounded-[18px] border border-dashed border-white/12 py-4">
        <h3 className="sr-only">{t("Yol haritasında")}</h3>
        <ul className="lp-marquee gap-9">
          {roadmap.map((r, i) => (
            <li
              key={`${r.title}-${i}`}
              aria-hidden={i >= ROADMAP.length || undefined}
              className="inline-flex items-center gap-2.5 text-[14.5px] whitespace-nowrap text-(--lp-ink-4)"
            >
              <span className="lp-soon">{t("Yakında")}</span>
              {t(r.title)} <span className="text-(--lp-ink-9)">· {t(r.body)}</span>
            </li>
          ))}
        </ul>
      </div>
    </Section>
  )
}
