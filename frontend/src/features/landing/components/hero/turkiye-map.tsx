import { useId } from "react"
import { motion, useReducedMotion } from "motion/react"

import { hubs, mapDots } from "@/features/landing/scene-data"

/** Yığının altında Türkiye: levhalarla aynı eğimde yatan net nokta haritası (batıdan doğuya turkuaz → açık turkuaz (KG); bir kısmı
 * parıldar) ve altı büyük şehirde dışa yayılan halka. Harita Motion ile belirir; sürekli parıltı CSS. Dekoratif. */
const DOTS = mapDots()
const HUBS = hubs()

const tone = (t: number) => `color-mix(in oklab, var(--iris-1) ${Math.round((1 - t) * 100)}%, var(--iris-2))`
const EASE = [0.2, 0.7, 0.2, 1] as const

export function TurkiyeMap() {
  const id = useId()
  const reduce = useReducedMotion()
  const glow = `${id}-glow`
  return (
    <motion.div
      className="hx-map"
      initial={reduce ? false : { opacity: 0, y: 24 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 1.1, delay: 0.5, ease: EASE }}
    >
      <svg viewBox="0 0 150 64">
        <defs>
          <filter id={glow} x="-50%" y="-50%" width="200%" height="200%">
            <feGaussianBlur stdDeviation="0.7" result="b" />
            <feMerge>
              <feMergeNode in="b" />
              <feMergeNode in="SourceGraphic" />
            </feMerge>
          </filter>
        </defs>
        <g>
          {DOTS.map((d) => (
            <circle
              key={`${d.x.toFixed(2)}-${d.y.toFixed(2)}`}
              className={d.twinkle ? "hx-dot-tw" : undefined}
              cx={d.x}
              cy={d.y}
              r={0.5}
              style={{ fill: tone(d.t), animationDelay: d.delay }}
            />
          ))}
        </g>
        <g filter={`url(#${glow})`}>
          {HUBS.map((h) => (
            <g key={`${h.x}-${h.y}`}>
              <circle
                className="hx-ring"
                cx={h.x}
                cy={h.y}
                r={1}
                fill="none"
                strokeWidth={0.35}
                style={{ stroke: tone(h.t), animationDelay: h.delay }}
              />
              <circle cx={h.x} cy={h.y} r={0.95} fill="var(--foreground)" />
            </g>
          ))}
        </g>
      </svg>
    </motion.div>
  )
}
