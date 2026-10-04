import type { ReactNode } from "react"
import { cn } from "cn"

import { GeneratedArt } from "./generated-art"

/**
 * Görsel kart (DNA › Ekran kalıpları): üstte addan üretilen manzara + rozet + mono kod + başlık,
 * altta ölçüler. `href` bileşeni verilirse kartın tamamı tıklanır (başlıktaki bağlantı kartı kaplar,
 * içerideki düğmeler üstte kalır).
 */
export function VisualCard({
  seed,
  badge,
  code,
  title,
  titleLink,
  actions,
  children,
  className,
}: {
  seed: string
  badge?: ReactNode
  code?: string
  title: string
  /** Başlığı saran bağlantı (ör. <Link ... className={STRETCHED}>); verilmezse düz başlık */
  titleLink?: (title: ReactNode) => ReactNode
  actions?: ReactNode
  children?: ReactNode
  className?: string
}) {
  return (
    <article
      className={cn(
        "group relative flex min-w-0 flex-col overflow-hidden rounded-xl border bg-card shadow-xs transition-[box-shadow,translate,border-color] duration-200",
        titleLink &&
          "hover:-translate-y-0.5 hover:shadow-md has-[a:focus-visible]:ring-3 has-[a:focus-visible]:ring-ring/50",
        className
      )}
    >
      <div className="relative h-36 shrink-0 overflow-hidden">
        <GeneratedArt seed={seed} className="transition-[scale] duration-500 group-hover:scale-105" />
        {badge && <div className="absolute top-3 left-3">{badge}</div>}
        {actions && <div className="absolute top-3 right-3 z-10">{actions}</div>}
        <div className="absolute inset-x-0 bottom-0 flex flex-col gap-1 p-4 text-white">
          {code && (
            <span className="flex items-center gap-2 font-mono text-[11px] font-medium tracking-widest uppercase opacity-90">
              <span className="h-3 w-1 rounded-full bg-white/90" aria-hidden />
              <span className="truncate" translate="no">
                {code}
              </span>
            </span>
          )}
          <h2 className="truncate text-lg leading-tight font-semibold drop-shadow-sm">
            {titleLink ? titleLink(title) : title}
          </h2>
        </div>
      </div>
      <div className="flex flex-1 flex-col gap-4 p-5">{children}</div>
    </article>
  )
}

/** Başlık bağlantısı kartın tamamını kaplasın (VisualCard titleLink ile). */
export const STRETCHED_LINK = "outline-none after:absolute after:inset-0 after:content-['']"

/** Görsel üstündeki cam efektli rozet. */
export function GlassBadge({
  children,
  tone = "neutral",
}: {
  children: ReactNode
  tone?: "success" | "warning" | "neutral"
}) {
  return (
    <span
      className={cn(
        "inline-flex h-6 items-center gap-1.5 rounded-full px-2.5 text-xs font-medium text-white backdrop-blur-md",
        tone === "success" && "bg-success/70",
        tone === "warning" && "bg-warning/75",
        tone === "neutral" && "bg-black/35"
      )}
    >
      {children}
    </span>
  )
}
