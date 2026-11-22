// YAMA(TL izni: docs/denetim/2026-11-23-yama-izni-dz2-izin-listesi.md): S12 izin listesi (ADR-094 ek 2, §15.34) — dosya
// birden çok bileşen dışa aktarır; DZ5 adım 11 kaynak ad kalıbına böler, en geç 2027-01-31.
import { cn } from "cn"
import { BotIcon, CheckIcon } from "lucide-react"
import { motion, useReducedMotion } from "motion/react"
import { useTranslation } from "react-i18next"

import { AGENT_POINTS, LAYERS, MODEL_MODES, TEMPLATES } from "../landing-page/content"
import { EASE, Reveal, Section, SectionHead, SoonBadge } from "./kit"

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
      <div aria-hidden className="lp-glow inset-1/4 bg-[rgb(139_92_246/0.18)]" />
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
            <span className={l.hub ? "text-white" : "text-[var(--iris)]"}>
              {l.n} {t(l.title)}
            </span>
            <span className="hidden text-[11px] tracking-[0.04em] text-[#8d91a3] normal-case sm:inline">
              {t(l.note)}
            </span>
          </span>
        </motion.div>
      ))}
    </figure>
  )
}

export function ModelHubSection() {
  const { t } = useTranslation()
  return (
    <Section id="models" labelledBy="model-title">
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
                    i === 0 ? "bg-[rgb(94_234_212/0.1)]" : "bg-white/[0.04]"
                  )}
                >
                  <span className="flex flex-col items-start gap-1.5">
                    <span className="text-[15.5px] font-medium">{t(m.title)}</span>
                    <SoonBadge soon={m.soon} onRequest={m.onRequest} />
                  </span>
                  <span className="text-sm leading-normal text-[#aeb2c2]">{t(m.body)}</span>
                </li>
              ))}
            </ul>
            <p className="mt-5 max-w-[520px] text-[13.5px] leading-relaxed text-[#8d91a3]">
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

/** Agent'lar: canlı akış şeması (tetikleyici → agent → onay → sistemler; çizgiler Motion ile çizilir, sinyal CSS ile
 * akar), üç özellik ve ışıklı şablon kartları. */
const TEMPLATE_GLOW = ["#5eead4", "#7aa8f0", "#8b5cf6", "#a07cf6"]

/** Düğüm merkezleri (şemanın yüzdesi): çizgiler merkezden merkeze, kutular opak olduğundan uçları kutunun altında
 * kalır; kutu ve çizgi aynı koordinatı kullandığından her genişlikte hizalı. */
const FLOW = { trigger: [12, 50], agent: [42, 50], approve: [66, 50], systems: [88, 0] } as const
const SYSTEMS = [23, 50, 77]

function AgentFlow() {
  const { t } = useTranslation()
  const reduce = useReducedMotion()
  const [tx, ty] = FLOW.trigger
  const [ax, ay] = FLOW.agent
  const [px, py] = FLOW.approve
  const sx = FLOW.systems[0]
  const paths = [
    `M${tx} ${ty} L${ax} ${ay}`,
    `M${ax} ${ay} L${px} ${py}`,
    ...SYSTEMS.map((y) => `M${px} ${py} C${(px + sx) / 2} ${py} ${(px + sx) / 2} ${y} ${sx} ${y}`),
  ]
  const at = (x: number, y: number) => ({ left: `${x}%`, top: `${y}%` })
  const box = "flex items-center justify-center border border-white/15 bg-[#2a2d3a]"
  const label = "absolute top-full left-1/2 mt-2.5 w-max -translate-x-1/2 text-center"
  return (
    <Reveal className="lp-gb mt-14 hidden md:block">
      <div className="in relative h-[320px] overflow-hidden bg-[radial-gradient(500px_240px_at_50%_50%,rgb(139_92_246/0.14),transparent_70%)]">
        <svg aria-hidden viewBox="0 0 100 100" preserveAspectRatio="none" className="absolute inset-0 size-full">
          {paths.map((d, i) => {
            const stroke = i >= 2 ? "var(--iris-2)" : "var(--iris)"
            return (
              <g key={d}>
                {/* Taban çizgi: bir kez çizilerek belirir (Motion pathLength) */}
                <motion.path
                  d={d}
                  fill="none"
                  stroke={stroke}
                  strokeOpacity={0.35}
                  strokeWidth={1.5}
                  vectorEffect="non-scaling-stroke"
                  initial={reduce ? false : { pathLength: 0 }}
                  whileInView={{ pathLength: 1 }}
                  viewport={{ once: true }}
                  transition={{ duration: 0.9, delay: 0.2 + Math.min(i, 2) * 0.3, ease: EASE }}
                />
                {/* Akan sinyal: çizim bitince yumuşakça görünür, sürekli akar (CSS) */}
                <motion.path
                  d={d}
                  fill="none"
                  stroke={stroke}
                  strokeWidth={1.8}
                  strokeLinecap="round"
                  strokeDasharray="2 10"
                  vectorEffect="non-scaling-stroke"
                  className="lp-flow"
                  initial={reduce ? false : { opacity: 0 }}
                  whileInView={{ opacity: 1 }}
                  viewport={{ once: true }}
                  transition={{ duration: 0.6, delay: 1.4 }}
                />
              </g>
            )
          })}
        </svg>
        <ol className="text-[13px] text-[#c3c6d3]">
          <li className="absolute -translate-1/2" style={at(tx, ty)}>
            <span className={cn(box, "h-16 w-[92px] flex-col gap-0.5 rounded-2xl")}>
              <span className="font-mono text-[11px] text-[var(--iris)]">08:00</span>
              <span className="text-xs">{t("her gün")}</span>
            </span>
            <span className={label}>
              {t("Tetikleyici")}
              <span className="block text-[11.5px] text-[#7d8296]">{t("zamanlanmış ya da olay")}</span>
            </span>
          </li>
          <li className="absolute -translate-1/2" style={at(ax, ay)}>
            <span
              className={cn(
                box,
                "size-[104px] rounded-[28px] border-[rgb(124_242_222/0.5)] shadow-[0_0_40px_-6px_rgb(94_234_212/0.5)]"
              )}
            >
              <BotIcon aria-hidden className="size-12 text-[var(--iris)]" strokeWidth={1.5} />
            </span>
            <span className={label}>
              {t("Agent")}
              <span className="block text-[11.5px] text-[#7d8296]">{t("yetki, kural, her adım kayıtta")}</span>
            </span>
          </li>
          <li className="absolute -translate-1/2" style={at(px, py)}>
            <span className={cn(box, "size-16 rounded-full border-[rgb(139_92_246/0.6)]")}>
              <CheckIcon aria-hidden className="size-6 text-[#c4a7ff]" />
            </span>
            <span className={label}>
              {t("Onay")}
              <span className="block text-[11.5px] text-[#7d8296]">{t("yazma işlemleri")}</span>
            </span>
          </li>
          {[t("İK"), "ERP", "Jira"].map((name, i) => (
            <li key={name} className="absolute -translate-1/2" style={at(sx, SYSTEMS[i])}>
              <span className={cn(box, "h-9 w-16 rounded-[10px]")}>{name}</span>
            </li>
          ))}
        </ol>
      </div>
    </Reveal>
  )
}

export function AgentsSection() {
  const { t } = useTranslation()
  return (
    <Section id="agents" labelledBy="agent-title">
      <div aria-hidden className="lp-glow top-20 left-1/4 h-[400px] w-[600px] bg-[rgb(94_234_212/0.07)]" />
      <SectionHead
        eyebrow={t("Agent Harness")}
        id="agent-title"
        title={t("Kendi agent'ınızı kod yazmadan kurun")}
        lead={t(
          "Hazır bir şablon seçin, sistemlerinize bağlayın, kurallarını belirleyin. Agent işini yapar, her adımı kayda geçer."
        )}
      />
      <AgentFlow />
      <ul className="mt-4 grid gap-4 md:grid-cols-3">
        {AGENT_POINTS.map((a, i) => (
          <Reveal
            as="li"
            key={a.title}
            delay={i * 0.1}
            className="flex flex-col gap-2 border-t border-[rgb(124_242_222/0.25)] px-1 pt-5"
          >
            <h3 className="text-[17px] font-medium">{t(a.title)}</h3>
            <p className="text-sm leading-relaxed text-[#aeb2c2]">{t(a.body)}</p>
          </Reveal>
        ))}
      </ul>
      <h3 className="mt-14 text-[13px] tracking-[0.1em] text-[#8d91a3] uppercase">{t("Hazır asistan şablonları")}</h3>
      <ul className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {TEMPLATES.map((tp, i) => (
          <Reveal
            as="li"
            key={tp.name}
            delay={i * 0.08}
            className={cn("lp-tile min-h-[180px] gap-2", tp.soon && "opacity-70")}
          >
            <span
              aria-hidden
              className="absolute -top-8 -right-8 size-[120px] rounded-full opacity-45 blur-[30px]"
              style={{ background: TEMPLATE_GLOW[i] }}
            />
            <span className="text-[11.5px] tracking-[0.1em] text-[var(--iris)] uppercase">{t(tp.dept)}</span>
            <span className="mt-auto text-[19px] font-medium">{t(tp.name)}</span>
            <SoonBadge soon={tp.soon} className="self-start" />
          </Reveal>
        ))}
      </ul>
    </Section>
  )
}
