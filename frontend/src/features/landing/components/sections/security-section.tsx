import { cn } from "cn"
import { useTranslation } from "react-i18next"

import { SECURITY } from "@/features/landing/content"
import { Eyebrow, Reveal, Section } from "@/features/landing/components/sections/kit-parts"

import "./security-orbit.css"

/** Güvenlik ve KVKK (KT, ADR-090 Ek 4 / Ek 5): ortada kalp gibi atan küre, kesik çizgili tam çember yörüngede altı
 * ikonlu düğüm ve yanlarında maddeler, başlık sol üstte; 1280 px altında başlık ve küre üstte, maddeler liste (tablette
 * iki, telefonda tek sütun). Küre ve yörünge dekoratif (`figure` değil); hareketler
 * CSS, azaltılmış harekette durur. */
export function SecuritySection() {
  const { t } = useTranslation()
  return (
    <Section id="security" labelledBy="security-title" className="lp-tone-navy">
      <div className="lp-orbit">
        <div className="lp-orbit-head">
          <Eyebrow>{t("Güvenlik ve KVKK")}</Eyebrow>
          <h2 id="security-title" className="lp-h2 lp-orbit-title">
            {t("Veriniz binadan çıkmaz.")}
          </h2>
        </div>
        <div aria-hidden className="lp-orbit-ring" />
        <div aria-hidden className="lp-orb">
          <span className="lp-orb-glow-ring" />
          <span className="lp-orb-halo" />
          <span className="lp-orb-halo blur" />
          <span className="lp-orb-dots" />
        </div>
        <ul className="lp-orbit-list">
          {SECURITY.map((s, i) => (
            <Reveal as="li" key={s.title} delay={0.1 + i * 0.08} className={cn("lp-orbit-item", `p${i + 1}`)}>
              <span aria-hidden className="lp-orbit-node">
                <s.icon className="size-9" strokeWidth={1.6} />
              </span>
              <div className="lp-orbit-text">
                <h3 className="text-[22px] leading-snug font-medium">{t(s.title)}</h3>
                <p className="text-[15px] leading-relaxed text-(--lp-ink-6)">{t(s.body)}</p>
              </div>
            </Reveal>
          ))}
        </ul>
      </div>
    </Section>
  )
}
