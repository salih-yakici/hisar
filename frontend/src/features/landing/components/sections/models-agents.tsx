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

function AgentFlow() {
  const { t } = useTranslation()
  const reduce = useReducedMotion()
  const draw = (i: number) =>
    reduce
      ? {}
      : {
          initial: { pathLength: 0 },
          whileInView: { pathLength: 1 },
          viewport: { once: true },
          transition: { duration: 1, delay: 0.2 + i * 0.25, ease: EASE },
        }
  const box = "flex items-center justify-center border border-white/15 bg-white/[0.04]"
  return (
    <Reveal className="lp-gb mt-14 hidden md:block">
      <div className="in relative h-[300px] overflow-hidden bg-[radial-gradient(500px_240px_at_50%_50%,rgb(139_92_246/0.14),transparent_70%)]">
        <svg aria-hidden viewBox="0 0 1000 300" preserveAspectRatio="none" className="absolute inset-0 size-full">
          {[
            "M150 150 L 400 150",
            "M500 150 L 640 150",
            "M720 150 C 790 150, 790 70, 860 70 M720 150 L 860 150 M720 150 C 790 150, 790 230, 860 230",
          ].map((d, i) => (
            <motion.path
              key={d}
              d={d}
              fill="none"
              stroke={i === 2 ? "var(--iris-2)" : "var(--iris)"}
              strokeWidth={1.5}
              strokeDasharray="5 7"
              className="lp-dash"
              {...draw(i)}
            />
          ))}
        </svg>
        <ol className="text-[13px] text-[#c3c6d3]">
          <li className="absolute top-1/2 left-[7%] flex -translate-y-1/2 flex-col items-center gap-2 text-center">
            <span className={cn(box, "h-16 w-[92px] flex-col gap-0.5 rounded-2xl")}>
              <span className="font-mono text-[11px] text-[var(--iris)]">08:00</span>
              <span className="text-xs">{t("her gün")}</span>
            </span>
            {t("Tetikleyici")}
            <span className="text-[11.5px] text-[#7d8296]">{t("zamanlanmış ya da olay")}</span>
          </li>
          <li className="absolute top-1/2 left-[45%] flex -translate-1/2 flex-col items-center gap-2 text-center">
            <span
              className={cn(
                box,
                "lp-float size-[110px] rounded-[28px] border-[rgb(124_242_222/0.5)] shadow-[0_0_40px_-6px_rgb(94_234_212/0.5)]"
              )}
            >
              <BotIcon aria-hidden className="size-12 text-[var(--iris)]" strokeWidth={1.5} />
            </span>
            {t("Agent")}
            <span className="text-[11.5px] text-[#7d8296]">{t("yetki, kural, her adım kayıtta")}</span>
          </li>
          <li className="absolute top-1/2 left-[68%] flex -translate-1/2 flex-col items-center gap-2 text-center">
            <span className={cn(box, "size-16 rounded-full border-[rgb(139_92_246/0.6)]")}>
              <CheckIcon aria-hidden className="size-6 text-[#c4a7ff]" />
            </span>
            {t("Onay")}
            <span className="text-[11.5px] text-[#7d8296]">{t("yazma işlemleri")}</span>
          </li>
          {[
            ["top-[23%]", t("İK")],
            ["top-1/2", "ERP"],
            ["top-[77%]", "Jira"],
          ].map(([pos, label]) => (
            <li key={label} className={cn("absolute right-[5%] -translate-y-1/2", pos)}>
              <span className={cn(box, "rounded-[10px] px-3.5 py-2")}>{label}</span>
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
        title={t("Kurum kendi agent'ını tasarlar, Fabreon onunla büyür")}
        lead={t("Hazır departman şablonuyla başlayın, kendi süreçlerinize göre uyarlayın.")}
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
