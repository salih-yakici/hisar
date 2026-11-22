// YAMA(TL izni: docs/denetim/2026-11-23-yama-izni-dz2-izin-listesi.md): S12 izin listesi (ADR-094 ek 2, §15.34) — dosya
// birden çok bileşen dışa aktarır; DZ5 adım 11 kaynak ad kalıbına böler, en geç 2027-01-31.
import type { ReactNode } from "react"
import { cn } from "cn"
import { motion, useReducedMotion } from "motion/react"
import { useTranslation } from "react-i18next"

import type { Availability } from "../landing-page/content"

/** Karşılama alt bölümlerinin ortak parçaları (ADR-090): iris üst etiket, solan başlık, giriş metni, görünüme
 * girince yükselen sarmalayıcı (Motion, bir kez) ve "Yakında" / "Talep üzerine" rozeti. */
export const EASE = [0.2, 0.7, 0.2, 1] as const

export function Reveal({
  children,
  className,
  delay = 0,
  y = 24,
  as = "div",
}: {
  children: ReactNode
  className?: string
  delay?: number
  y?: number
  as?: "div" | "li"
}) {
  const reduce = useReducedMotion()
  const M = as === "li" ? motion.li : motion.div
  return (
    <M
      className={className}
      initial={reduce ? false : { opacity: 0, y }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true, margin: "-80px" }}
      transition={{ duration: 0.8, delay, ease: EASE }}
    >
      {children}
    </M>
  )
}

export function Eyebrow({ children, className }: { children: ReactNode; className?: string }) {
  return <span className={cn("lp-eyebrow", className)}>{children}</span>
}

export function SectionHead({
  eyebrow,
  id,
  title,
  lead,
  badge,
  className,
}: {
  eyebrow: string
  id: string
  title: string
  lead?: string
  badge?: ReactNode
  className?: string
}) {
  return (
    <Reveal className={cn("flex flex-col", className)}>
      <span className="flex items-center gap-3">
        <Eyebrow>{eyebrow}</Eyebrow>
        {badge}
      </span>
      <h2 id={id} className="lp-h2">
        {title}
      </h2>
      {lead && <p className="lp-lead">{lead}</p>}
    </Reveal>
  )
}

export function SoonBadge({ soon, onRequest, className }: Availability & { className?: string }) {
  const { t } = useTranslation()
  if (!soon && !onRequest) return null
  return <span className={cn("lp-soon", className)}>{soon ? t("Yakında") : t("Talep üzerine")}</span>
}

/** Bölüm kabuğu: kimlik, başlık bağı ve geniş dikey boşluk; ayırıcı çizgi yok (boşluk ve ışık ayırır). */
export function Section({
  id,
  labelledBy,
  children,
  className,
}: {
  id?: string
  labelledBy: string
  children: ReactNode
  className?: string
}) {
  return (
    <section
      id={id}
      aria-labelledby={labelledBy}
      className={cn("relative scroll-mt-20 overflow-x-clip py-20 lg:py-28", className)}
    >
      <div className="mx-auto max-w-[1240px] px-4 sm:px-8 lg:px-14">{children}</div>
    </section>
  )
}
