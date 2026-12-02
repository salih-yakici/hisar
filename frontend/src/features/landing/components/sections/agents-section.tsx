import { cn } from "cn"
import { BotIcon, CheckIcon } from "lucide-react"
import { motion, useReducedMotion } from "motion/react"
import { useTranslation } from "react-i18next"

import { AGENT_POINTS, TEMPLATES } from "@/features/landing/content"
import { EASE, Reveal, Section, SectionHead, SoonBadge } from "@/features/landing/components/sections/kit-parts"

/** Agent'lar: canlı akış şeması (tetikleyici → agent → onay → sistemler; çizgiler Motion ile çizilir, sinyal CSS ile
 * akar), üç özellik ve ışıklı şablon kartları. */
const TEMPLATE_GLOW = ["var(--iris-1)", "var(--lp-glow-blue)", "var(--iris-2)", "var(--lp-glow-violet)"]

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
  const box = "flex items-center justify-center border border-white/15 bg-secondary"
  const label = "absolute top-full left-1/2 mt-2.5 w-max -translate-x-1/2 text-center"
  return (
    <Reveal className="lp-gb mt-14 hidden md:block">
      <div className="in lp-glow-violet-center relative h-[320px] overflow-hidden">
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
        <ol className="text-label text-(--lp-ink-4)">
          <li className="absolute -translate-1/2" style={at(tx, ty)}>
            <span className={cn(box, "h-16 w-[92px] flex-col gap-0.5 rounded-2xl")}>
              <span className="font-mono text-2xs text-(--lp-label)">08:00</span>
              <span className="text-xs">{t("her gün")}</span>
            </span>
            <span className={label}>
              {t("Tetikleyici")}
              <span className="block text-[11.5px] text-(--lp-ink-9)">{t("zamanlanmış ya da olay")}</span>
            </span>
          </li>
          <li className="absolute -translate-1/2" style={at(ax, ay)}>
            <span className={cn(box, "lp-hub-glow size-[104px] rounded-[28px] border-(--iris)/50")}>
              <BotIcon aria-hidden className="size-12 text-[var(--iris)]" strokeWidth={1.5} />
            </span>
            <span className={label}>
              {t("Agent")}
              <span className="block text-[11.5px] text-(--lp-ink-9)">{t("yetki, kural, her adım kayıtta")}</span>
            </span>
          </li>
          <li className="absolute -translate-1/2" style={at(px, py)}>
            <span className={cn(box, "size-16 rounded-full border-(--iris-2)/60")}>
              <CheckIcon aria-hidden className="size-6 text-(--lp-violet-soft)" />
            </span>
            <span className={label}>
              {t("Onay")}
              <span className="block text-[11.5px] text-(--lp-ink-9)">{t("yazma işlemleri")}</span>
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
    <Section id="agents" labelledBy="agent-title" className="lp-tone-violet">
      <div aria-hidden className="lp-glow top-20 left-1/4 h-[400px] w-[600px] bg-(--iris-1)/7" />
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
            className="flex flex-col gap-2 border-t border-(--iris)/25 px-1 pt-5"
          >
            <h3 className="text-[17px] font-medium">{t(a.title)}</h3>
            <p className="text-sm leading-relaxed text-(--lp-ink-6)">{t(a.body)}</p>
          </Reveal>
        ))}
      </ul>
      <h3 className="mt-14 text-label tracking-[0.1em] text-subtle uppercase">{t("Hazır asistan şablonları")}</h3>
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
            <span className="text-[11.5px] tracking-[0.1em] text-(--lp-label) uppercase">{t(tp.dept)}</span>
            <span className="mt-auto text-[19px] font-medium">{t(tp.name)}</span>
            <SoonBadge soon={tp.soon} className="self-start" />
          </Reveal>
        ))}
      </ul>
    </Section>
  )
}
