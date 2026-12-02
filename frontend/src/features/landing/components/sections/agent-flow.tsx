import { cn } from "cn"
import { BotIcon, CheckIcon, ShieldCheckIcon } from "lucide-react"
import { motion, useReducedMotion } from "motion/react"
import { useTranslation } from "react-i18next"

import {
  AGENT_GUARDS,
  AGENT_GUARDS_LABEL,
  AGENT_MEMORY,
  AGENT_TOOLS,
  AGENT_TRIGGERS,
} from "@/features/landing/agent-content"
import { EASE, Reveal } from "@/features/landing/components/sections/kit-parts"

/** Şema koordinatları (KH, K2): ≥1280 px'te kutular şemanın yüzdesine yerleşir (tasarım 1312 × 540'tan); yükseklik
 * sabit (540 px), bu yüzden dikey yüzdeler pikselle birebir. Halka ve rozet aralığı piksel (çember bozulmaz). Çizgiler
 * kutuların altında başlayıp biter (kutular opak); <1280 px'te `position: static` konumları etkisiz kılar, aynı DOM
 * dikey akışa döner (çift okuma yok). */
const CORE = { x: 45.7, y: 46.3 } as const
const TRIGGER_Y = [20.4, 38.9, 57.4, 75.9]
const TOOL_ROW_Y = [24.1, 46.3, 68.5]
const GUARD_AT = [
  { left: `${CORE.x}%`, top: "16.7%" },
  { left: `calc(${CORE.x}% - 113px)`, top: "67.2%" },
  { left: `calc(${CORE.x}% + 113px)`, top: "67.2%" },
]
/** Çizgi uçları (%): tetikleyici kartının içi, halka kenarı (yarıçap 160 px ≈ 14 %), kapının ortası, araç kartının içi. */
const X = { trigger: 15, ringIn: 31.7, ringOut: 59.6, gate: 65, tools: 71.5 } as const

function FlowLines() {
  const reduce = useReducedMotion()
  const { y } = CORE
  const mid = (X.gate + X.tools) / 2
  const paths = [
    ...TRIGGER_Y.map((ty) => ({ d: `M${X.trigger} ${ty} C27 ${ty} 27 ${y} ${X.ringIn} ${y}`, out: false })),
    { d: `M${X.ringOut} ${y} L${X.gate} ${y}`, out: true },
    ...TOOL_ROW_Y.map((ry) => ({ d: `M${X.gate} ${y} C${mid} ${y} ${mid} ${ry} ${X.tools} ${ry}`, out: true })),
  ]
  return (
    <svg
      aria-hidden
      viewBox="0 0 100 100"
      preserveAspectRatio="none"
      className="absolute inset-0 hidden size-full xl:block"
    >
      {paths.map(({ d, out }, i) => {
        const stroke = out ? "var(--lp-label)" : "var(--iris-1)"
        return (
          <g key={d}>
            {/* Taban çizgi: bir kez çizilerek belirir (Motion pathLength) */}
            <motion.path
              d={d}
              fill="none"
              stroke={stroke}
              strokeOpacity={0.38}
              strokeWidth={1.5}
              vectorEffect="non-scaling-stroke"
              initial={reduce ? false : { pathLength: 0 }}
              whileInView={{ pathLength: 1 }}
              viewport={{ once: true }}
              transition={{ duration: 0.9, delay: 0.2 + (out ? 0.6 : 0) + (i % 4) * 0.08, ease: EASE }}
            />
            {/* Akan sinyal: çizim bitince görünür, sürekli akar (CSS; azaltılmış harekette durur) */}
            <motion.path
              d={d}
              fill="none"
              stroke={stroke}
              strokeWidth={1.5}
              strokeLinecap="round"
              strokeDasharray="2 10"
              vectorEffect="non-scaling-stroke"
              className="lp-flow"
              initial={reduce ? false : { opacity: 0 }}
              whileInView={{ opacity: 1 }}
              viewport={{ once: true }}
              transition={{ duration: 0.6, delay: 1.6 }}
            />
          </g>
        )
      })}
    </svg>
  )
}

/** Dikey akışta (<1280 px) öğeleri bağlayan kısa kesikli çizgi. */
const Connector = () => <span aria-hidden className="lp-ah-link xl:hidden" />

/** Agent Harness akış şeması: tetikleyiciler → guardrail halkalı agent (hafızasıyla) → onay kapısı → araçlar. */
export function AgentFlow() {
  const { t } = useTranslation()
  const label = "text-2xs tracking-[0.16em] text-(--lp-ink-9) uppercase"
  return (
    <Reveal className="mt-12">
      <div
        role="group"
        aria-label={t(
          "Tetikleyiciler agent'ı başlatır; agent guardrail halkasının içinde çalışır; araçlara giden yazma işlemleri onay kapısından geçer"
        )}
        className="lp-ah-flow relative flex flex-col items-center gap-4 p-5 sm:p-8 xl:block xl:h-[540px] xl:p-0"
      >
        <FlowLines />
        <span id="agent-triggers" className={cn(label, "self-start xl:absolute xl:top-[30px] xl:left-10")}>
          {t("Tetikleyici")}
        </span>
        <ul aria-labelledby="agent-triggers" className="grid w-full grid-cols-2 gap-3 sm:grid-cols-4 xl:block">
          {AGENT_TRIGGERS.map((tr, i) => (
            <li
              key={tr.name}
              className="lp-ah-card flex flex-col items-start gap-2 p-3.5 lg:flex-row lg:items-center lg:gap-3 xl:absolute xl:left-10 xl:h-[68px] xl:w-[220px] xl:-translate-y-1/2 xl:py-0"
              style={{ top: `${TRIGGER_Y[i]}%` }}
            >
              <span aria-hidden className="lp-ah-ico size-9">
                <tr.icon className="size-[18px]" strokeWidth={1.8} />
              </span>
              <span className="flex min-w-0 flex-col gap-0.5">
                <span className="text-sm font-medium">{t(tr.name)}</span>
                <span className="text-xs text-(--lp-ink-8)">
                  {tr.time && <span className="font-mono text-(--lp-label)">{tr.time} </span>}
                  {t(tr.note)}
                </span>
              </span>
            </li>
          ))}
        </ul>
        <Connector />
        <span
          aria-hidden
          className="lp-ah-ring absolute hidden size-[320px] -translate-1/2 xl:block"
          style={{ left: `${CORE.x}%`, top: `${CORE.y}%` }}
        />
        <div
          className="lp-ah-core flex size-[180px] shrink-0 flex-col items-center justify-center gap-2.5 xl:absolute xl:-translate-1/2"
          style={{ left: `${CORE.x}%`, top: `${CORE.y}%` }}
        >
          <BotIcon aria-hidden className="size-[46px] text-(--iris-1)" strokeWidth={1.5} />
          <span className="text-[17px] font-medium">{t("Agent")}</span>
          <span className="font-mono text-2xs text-(--lp-ink-8)">{t("planla → araç → gözle")}</span>
        </div>
        <ul aria-label={t(AGENT_GUARDS_LABEL)} className="flex flex-wrap justify-center gap-2 xl:block">
          {AGENT_GUARDS.map((g, i) => (
            <li
              key={g}
              className={cn(
                "lp-ah-badge whitespace-nowrap xl:absolute xl:-translate-1/2",
                i === 0 && "main inline-flex items-center gap-2"
              )}
              style={GUARD_AT[i]}
            >
              {i === 0 && <ShieldCheckIcon aria-hidden className="size-3.5 text-(--iris-1)" strokeWidth={2} />}
              {t(g)}
            </li>
          ))}
        </ul>
        <ul
          aria-label={t("Agent'ın hafızası")}
          className="flex flex-wrap justify-center gap-2 xl:absolute xl:w-[360px] xl:-translate-x-1/2"
          style={{ left: `${CORE.x}%`, top: "83%" }}
        >
          {AGENT_MEMORY.map((m) => (
            <li key={m} className="lp-ah-chip">
              {t(m)}
            </li>
          ))}
        </ul>
        <Connector />
        <div className="lp-ah-gatebar flex w-full max-w-md items-center gap-3 px-4 py-3 xl:contents">
          <span
            className="lp-ah-gate flex shrink-0 items-center justify-center xl:absolute xl:top-[96px] xl:h-[308px] xl:w-14"
            style={{ left: "62.5%" }}
          >
            <span aria-hidden className="lp-ah-gate-dot lp-pulse">
              <CheckIcon className="size-4" strokeWidth={2.4} />
            </span>
          </span>
          <span
            className="text-xs leading-[1.45] text-(--lp-ink-5) xl:absolute xl:top-[77.4%] xl:w-[108px] xl:-translate-x-1/2 xl:text-center"
            style={{ left: "calc(62.5% + 28px)" }}
          >
            <b className="font-semibold text-(--lp-ink-1)">{t("Onay kapısı")}</b>
            <br />
            {t("okuma serbest, yazma insan onayıyla")}
          </span>
        </div>
        <Connector />
        <span id="agent-tools" className={cn(label, "self-start xl:absolute xl:top-[30px]")} style={{ left: "70.1%" }}>
          {t("Araçlar ve bağlantılar")}
        </span>
        <ul
          aria-labelledby="agent-tools"
          className="grid w-full grid-cols-2 gap-3 lg:grid-cols-3 xl:absolute xl:top-[76px] xl:right-10 xl:w-auto xl:auto-rows-[108px] xl:grid-cols-2"
          style={{ left: "70.1%" }}
        >
          {AGENT_TOOLS.map((tool) => (
            <li key={tool.name} className="lp-ah-card flex flex-col gap-1.5 p-3.5 xl:p-3">
              <span className="flex items-center gap-2">
                <tool.icon aria-hidden className="size-5 shrink-0 text-(--iris-1)" strokeWidth={1.8} />
                <span className="text-sm leading-tight font-medium">{t(tool.name)}</span>
              </span>
              <span className="text-xs leading-[1.4] text-(--lp-ink-8)">{t(tool.note)}</span>
            </li>
          ))}
        </ul>
      </div>
    </Reveal>
  )
}
