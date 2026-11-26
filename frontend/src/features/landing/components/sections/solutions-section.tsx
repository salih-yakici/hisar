import { cn } from "cn"
import { useTranslation } from "react-i18next"

import { SOLUTIONS, SOLUTION_POINTS } from "@/features/landing/content"
import { Reveal, Section, SectionHead, SoonBadge } from "@/features/landing/components/sections/kit-parts"

import "./solutions.css"

/** Marketplace (KT, ADR-090 Ek 4): sektör başına ayrı, okunur kart — ikon, sektör adı, çözüm adı; kart tonu
 * `lp-sol-<ton>` (renk `solutions.css`'te). Kartlar görünüme girince sırayla yükselir; azaltılmış harekette durağan. */
export function SolutionsSection() {
  const { t } = useTranslation()
  return (
    <Section id="solutions" labelledBy="solutions-title" className="lp-tone-violet">
      <div className="flex flex-wrap items-end justify-between gap-x-12 gap-y-8">
        <SectionHead
          eyebrow={t("Marketplace")}
          badge={<SoonBadge soon />}
          id="solutions-title"
          title={t("Sektörünüze hazır çözümler")}
          lead={t(
            "İş ortaklarımızın geliştirdiği, sektöre özel hazır agent'lar tek vitrinde. Sıfırdan kurmadan seçin, kendi verinizle çalıştırın."
          )}
          className="min-w-0 flex-[1_1_480px]"
        />
        <ul className="flex min-w-0 flex-col gap-2.5">
          {SOLUTION_POINTS.map((p) => (
            <li key={p.title} className="flex gap-3 text-[14.5px]">
              <span aria-hidden className="mt-[11px] h-px w-[18px] shrink-0 bg-[var(--iris)]" />
              <span>
                <b className="font-medium">{t(p.title)}</b> <span className="text-(--lp-ink-8)">· {t(p.body)}</span>
              </span>
            </li>
          ))}
        </ul>
      </div>
      <ul className="lp-sol-grid">
        {SOLUTIONS.map((s, n) => (
          <Reveal as="li" key={s.sector} delay={0.05 * n} className={cn("lp-sol", `lp-sol-${s.tone}`)}>
            <span className="lp-sol-sector">
              <span aria-hidden className="lp-sol-icon">
                <s.icon className="size-[22px]" strokeWidth={1.7} />
              </span>
              {t(s.sector)}
            </span>
            <h3 className="text-[22px] leading-snug font-medium">{t(s.name)}</h3>
          </Reveal>
        ))}
      </ul>
    </Section>
  )
}
