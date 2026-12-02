import { cn } from "cn"
import { CheckIcon, ChevronRightIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { AGENT_TEMPLATES, LEVEL_BAR_WIDTHS, SAMPLE_TRACE, STUDIO_STEPS } from "@/features/landing/agent-content"
import { AgentFlow } from "@/features/landing/components/sections/agent-flow"
import { Reveal, Section, SectionHead } from "@/features/landing/components/sections/kit-parts"
import { formatSeconds } from "@/lib/format"
import { lookup } from "@/lib/lookup"
import { TASK_LEVELS } from "@/lib/task-levels"
import "./agent-harness.css"

/** Şablon kartlarının köşe ışığı (sırayla). */
const TEMPLATE_GLOW = ["var(--iris-1)", "var(--lp-glow-blue)", "var(--iris-2)", "var(--lp-glow-violet)"]

/** Agent Studio: kurdan yayına dört adım; geniş ekranda adımlar arası ok. */
function StudioStrip() {
  const { t } = useTranslation()
  return (
    <Reveal className="mt-12 flex flex-col gap-4">
      <div className="flex flex-wrap items-baseline gap-x-4 gap-y-1">
        <h3 id="agent-studio" className="text-label tracking-[0.14em] text-(--lp-label) uppercase">
          {t("Agent Studio")}
        </h3>
        <p className="text-sm text-(--lp-ink-6)">{t("Kod yazmadan, dört adımda yayında.")}</p>
      </div>
      <ol aria-labelledby="agent-studio" className="lp-ah-panel grid sm:grid-cols-2 lg:grid-cols-4">
        {STUDIO_STEPS.map((s, i) => (
          <li key={s.name} className="lp-ah-step relative flex flex-col gap-2.5 px-6 py-5 lg:px-7 lg:py-6">
            <span className="flex items-center gap-3">
              <span aria-hidden className={cn("lp-ah-ico size-[34px]", s.accent && "lime")}>
                <s.icon className="size-[18px]" strokeWidth={1.8} />
              </span>
              <span className="font-mono text-xs text-(--lp-ink-9)">{String(i + 1).padStart(2, "0")}</span>
              <span className="text-lg font-medium">{t(s.name)}</span>
            </span>
            <span className="text-[13.5px] leading-[1.55] text-(--lp-ink-6)">
              {t(s.body)}
              {s.code && (
                <>
                  {" "}
                  <code className="font-mono text-[12.5px] text-(--lp-label)">{t(s.code)}</code>
                </>
              )}
            </span>
            {i < STUDIO_STEPS.length - 1 && (
              <span aria-hidden className="lp-ah-step-arrow absolute top-[41px] -right-[11px] z-[1] hidden lg:flex">
                <ChevronRightIcon className="size-2.5" strokeWidth={3} />
              </span>
            )}
          </li>
        ))}
      </ol>
    </Reveal>
  )
}

function CardHead({ id, title, body, badge }: { id: string; title: string; body: string; badge?: string }) {
  return (
    <div className="flex flex-col gap-1.5">
      <span className="flex flex-wrap items-center gap-x-3 gap-y-1">
        <h3 id={id} className="text-xl font-medium">
          {title}
        </h3>
        {badge && <span className="lp-ah-sample">{badge}</span>}
      </span>
      <p className="text-sm leading-[1.55] text-(--lp-ink-6)">{body}</p>
    </div>
  )
}

/** Örnek koşu izi (K1) ve otonom görev kademeleri (adlar ürünün kendisinden, `TASK_LEVELS`). */
function TraceAndLevels() {
  const { t } = useTranslation()
  return (
    <div className="mt-6 grid gap-6 lg:grid-cols-[minmax(0,1.35fr)_minmax(0,1fr)]">
      <Reveal className="lp-ah-panel flex flex-col gap-[18px] p-5 sm:p-7">
        <CardHead
          id="agent-trace"
          title={t("Her adım koşu izinde")}
          badge={t("Örnek koşu")}
          body={t(
            "Hangi araç çağrıldı, ne kadar sürdü, kim onayladı. İzleme sorunun ve cevabın içeriğini loglara yazmaz."
          )}
        />
        <ol aria-labelledby="agent-trace" className="flex flex-col gap-0.5 font-mono text-[13px]">
          {SAMPLE_TRACE.map((row) => (
            <li
              key={row.name}
              className={cn(
                "lp-ah-trace grid grid-cols-[48px_10px_minmax(0,1fr)] items-center gap-x-3 gap-y-1 px-3.5 py-[11px] sm:grid-cols-[56px_14px_minmax(0,1fr)_auto]",
                row.write && "write"
              )}
            >
              <span className="text-(--lp-ink-9)">{t("{{n}} sn", { n: formatSeconds(row.ms) })}</span>
              <span aria-hidden className={cn("lp-ah-dot", row.tone)} />
              <span className="[overflow-wrap:anywhere]">{row.translate ? t(row.name) : row.name}</span>
              <span className="lp-ah-detail col-start-3 inline-flex items-center gap-1.5 font-sans text-xs text-(--lp-ink-8) sm:col-start-auto">
                {row.write && <CheckIcon aria-hidden className="size-3 text-(--iris)" strokeWidth={2.6} />}
                {t(row.detail)}
              </span>
            </li>
          ))}
        </ol>
      </Reveal>
      <Reveal delay={0.1} className="lp-ah-panel flex flex-col gap-[18px] p-5 sm:p-7">
        <CardHead
          id="agent-levels"
          title={t("Otonom görevler, kademe kademe")}
          body={t(
            "Zamanlanmış ya da olayla tetiklenen işler. Görev güven kazandıkça bir üst kademeye geçer; eşikleri kurum belirler."
          )}
        />
        <ol aria-labelledby="agent-levels" className="flex flex-col gap-2">
          {Object.entries(TASK_LEVELS).map(([n, label]) => (
            <li key={n} className="grid grid-cols-[28px_minmax(0,1fr)] items-center gap-3">
              <span className="font-mono text-[13px] text-(--lp-ink-9)">{n}</span>
              <span
                className="lp-ah-level min-w-max px-3 py-2 text-[13px] whitespace-nowrap"
                style={{ width: `${lookup(LEVEL_BAR_WIDTHS, n) ?? 100}%` }}
              >
                {t(label)}
              </span>
            </li>
          ))}
        </ol>
      </Reveal>
    </div>
  )
}

/** Agent'lar (KH): başlık ve API girişi, akış şeması, Agent Studio şeridi, koşu izi ve kademeler, hazır şablonlar. */
export function AgentsSection() {
  const { t } = useTranslation()
  return (
    <Section id="agents" labelledBy="agent-title" className="lp-tone-violet lp-ah">
      <div className="flex flex-col gap-6 lg:flex-row lg:items-end lg:justify-between lg:gap-10">
        <SectionHead
          eyebrow={t("Agent Harness")}
          id="agent-title"
          title={t("Agent'ınızı kurun, sistemlerinize bağlayın, güvenle çalıştırın.")}
          lead={t(
            "Araçlar, bağlantılar, kod çalıştırma, bellek ve koruma kuralları aynı çatı altında. Agent işini yapar; yazma işlemleri onaydan geçer, her adım koşu izinde görünür."
          )}
        />
        <Reveal delay={0.1} className="flex shrink-0 flex-col items-start gap-2.5 lg:items-end">
          <span className="text-2xs tracking-[0.16em] text-(--lp-ink-9) uppercase">{t("Portaldan ya da API'den")}</span>
          <code className="lp-ah-code">
            <span className="text-(--lp-label)">POST</span> /v1/runs
          </code>
        </Reveal>
      </div>
      <AgentFlow />
      <StudioStrip />
      <TraceAndLevels />
      <h3 id="agent-templates" className="mt-12 text-label tracking-[0.14em] text-subtle uppercase">
        {t("Hazır asistan şablonları")}
      </h3>
      <ul aria-labelledby="agent-templates" className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {AGENT_TEMPLATES.map((tp, i) => (
          <Reveal
            as="li"
            key={tp.name}
            delay={i * 0.08}
            className="lp-tile min-h-[120px] justify-between gap-2 rounded-[18px] px-5 py-[18px]"
          >
            <span
              aria-hidden
              className="absolute -top-10 -right-10 size-[120px] rounded-full opacity-25 blur-[30px]"
              style={{ background: TEMPLATE_GLOW[i] }}
            />
            <span className="text-[11.5px] tracking-[0.1em] text-(--lp-label) uppercase">{t(tp.dept)}</span>
            <span className="text-lg font-medium">{t(tp.name)}</span>
          </Reveal>
        ))}
      </ul>
    </Section>
  )
}
