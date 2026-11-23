import type { ReactNode } from "react"
import { cn } from "cn"

import { GeneratedArt } from "./generated-art"

/**
 * Görsel kart (DNA › Ekran kalıpları): üstte addan üretilen manzara + rozet + mono kod + başlık,
 * altta ölçüler. `titleLink` verilirse kartın TAMAMI tıklanır: bağlantı kartın doğrudan çocuğu olan bir
 * katmandır (başlık kaplamasının içinde değil — orada yalnız başlık alanını kaplıyordu). Alt kısımdaki
 * metin tıklamayı katmana geçirir; içerideki düğme ve bağlantılar yine kendileri tıklanır.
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
  art,
  leading,
}: {
  seed: string
  /** Görsel (verilmezse addan üretilen manzara) — asistanlar kendi desenini verir */
  art?: ReactNode
  /** Başlığın solunda (ör. asistan avatarı) */
  leading?: ReactNode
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
        <div className="h-full w-full transition-[scale] duration-500 group-hover:scale-105">
          {art ?? <GeneratedArt seed={seed} />}
        </div>
        {badge && <div className="absolute top-3 left-3">{badge}</div>}
        {actions && <div className="absolute top-3 right-3 z-10">{actions}</div>}
        <div className="absolute inset-x-0 bottom-0 flex items-end gap-3 p-4 text-on-media">
          {leading}
          <div className="flex min-w-0 flex-1 flex-col gap-1">
            {code && (
              <span className="flex items-center gap-2 font-mono text-2xs font-medium tracking-widest uppercase opacity-90">
                <span className="h-3 w-1 rounded-full bg-on-media/90" aria-hidden />
                <span className="truncate" translate="no">
                  {code}
                </span>
              </span>
            )}
            <h2 className="truncate text-lg leading-tight font-semibold drop-shadow-sm">{title}</h2>
          </div>
        </div>
      </div>
      {titleLink?.(<span className="sr-only">{title}</span>)}
      <div
        className={cn(
          "flex flex-1 flex-col gap-4 p-5",
          titleLink &&
            "pointer-events-none relative z-[2] [&_a]:pointer-events-auto [&_button]:pointer-events-auto [&_input]:pointer-events-auto"
        )}
      >
        {children}
      </div>
    </article>
  )
}

/** Kartın tamamını kaplayan bağlantı katmanı (VisualCard titleLink ile); erişilebilir adı başlık. */
export const STRETCHED_LINK = "absolute inset-0 z-[1] rounded-xl outline-none"

/** Görsel üstündeki cam efektli rozet. */
export function GlassBadge({
  children,
  tone = "neutral",
}: {
  children: ReactNode
  tone?: "success" | "warning" | "neutral" | "voice"
}) {
  return (
    <span
      className={cn(
        "inline-flex h-6 items-center gap-1.5 rounded-full px-2.5 text-xs font-medium text-on-media backdrop-blur-md",
        tone === "success" && "bg-success/70",
        tone === "warning" && "bg-warning/75",
        tone === "neutral" && "bg-scrim/35",
        tone === "voice" && "bg-voice/80"
      )}
    >
      {children}
    </span>
  )
}
