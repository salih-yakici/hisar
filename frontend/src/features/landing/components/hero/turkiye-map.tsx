import { useId } from "react"
import { motion, useReducedMotion } from "motion/react"

import { beams, hubs, mapDots } from "@/features/landing/scene-data"

/** Yığının altında Türkiye: net nokta haritası (batıdan doğuya iris yeşili → mor; bir kısmı parıldar), altı büyük
 * şehirde dışa yayılan halka ve bu şehirlerden yükselip yığının altında birleşen ışık dalları. Harita ve dallar
 * Motion ile belirir (dallar çizilerek); sürekli parıltı ve ışık atımları CSS. Dekoratif. */
const DOTS = mapDots()
const HUBS = hubs()
const { branches: BRANCHES, twigs: TWIGS } = beams()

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

export function LightBeams() {
  const id = useId()
  const reduce = useReducedMotion()
  const grad = `${id}-beam`
  const cone = `${id}-cone`
  const draw = (i: number) =>
    reduce
      ? {}
      : {
          initial: { pathLength: 0 },
          animate: { pathLength: 1 },
          transition: { duration: 1.4, delay: 0.9 + i * 0.08, ease: EASE },
        }
  return (
    <svg className="hx-beam" viewBox="0 0 100 100" preserveAspectRatio="none">
      <defs>
        <linearGradient id={grad} x1="0" y1="96" x2="0" y2="56" gradientUnits="userSpaceOnUse">
          <stop offset="0" stopColor="var(--iris-1)" stopOpacity={0.2} />
          <stop offset="0.45" stopColor="var(--iris-1)" stopOpacity={0.9} />
          <stop offset="0.85" stopColor="var(--foreground)" stopOpacity={0.95} />
          <stop offset="1" stopColor="var(--iris-2)" stopOpacity={0} />
        </linearGradient>
        <radialGradient id={cone} cx="50" cy="70" r="20" gradientUnits="userSpaceOnUse">
          <stop offset="0" stopColor="var(--iris-1)" stopOpacity={0.35} />
          <stop offset="1" stopColor="var(--iris-1)" stopOpacity={0} />
        </radialGradient>
      </defs>
      <ellipse className="hx-cone" cx={50} cy={70} rx={9} ry={16} fill={`url(#${cone})`} />
      {TWIGS.map((d, i) => (
        <motion.path key={d} className="hx-br thin" d={d} stroke={`url(#${grad})`} {...draw(i)} />
      ))}
      {BRANCHES.map((b, i) => (
        <g key={b.d}>
          <motion.path className="hx-br glow" d={b.d} stroke={`url(#${grad})`} {...draw(i)} />
          <motion.path className="hx-br core" d={b.d} stroke={`url(#${grad})`} {...draw(i)} />
          <path className="hx-br pulse" d={b.d} style={{ animationDelay: b.delay }} />
        </g>
      ))}
    </svg>
  )
}
