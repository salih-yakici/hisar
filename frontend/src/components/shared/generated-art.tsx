import { useId, useMemo } from "react"
import { cn } from "cn"

/**
 * Addan/kimlikten türetilen soyut "manzara" (DNA › Kart görseli): her kart farklı, aynı girdi hep aynı.
 * Tema grafik renklerini kullanır; dosya, telif, dış kaynak yok. Dekoratif — ekran okuyucudan gizli.
 */
const PALETTES: [string, string, string][] = [
  ["var(--chart-1)", "var(--chart-2)", "var(--chart-4)"],
  ["var(--chart-2)", "var(--chart-4)", "var(--chart-1)"],
  ["var(--chart-1)", "var(--chart-5)", "var(--chart-3)"],
  ["var(--chart-4)", "var(--chart-1)", "var(--chart-2)"],
  ["var(--chart-5)", "var(--chart-1)", "var(--chart-2)"],
  ["var(--chart-2)", "var(--chart-3)", "var(--chart-1)"],
]

export function hashSeed(text: string): number {
  let h = 2166136261
  for (let i = 0; i < text.length; i++) h = Math.imul(h ^ text.charCodeAt(i), 16777619)
  return h >>> 0
}

function rng(seed: number) {
  let s = seed || 1
  return () => {
    s ^= s << 13
    s ^= s >>> 17
    s ^= s << 5
    return ((s >>> 0) % 10_000) / 10_000
  }
}

function ridge(r: () => number, base: number, amp: number, w = 400, h = 160): string {
  const steps = 8
  const pts = Array.from({ length: steps + 1 }, (_, i) => [(i / steps) * w, base + (r() - 0.5) * amp])
  const d = pts.map(([x, y], i) => (i === 0 ? `M${x},${y}` : `L${x.toFixed(1)},${y.toFixed(1)}`)).join(" ")
  return `${d} L${w},${h} L0,${h} Z`
}

export function GeneratedArt({ seed, className }: { seed: string; className?: string }) {
  const uid = useId().replace(/:/g, "")
  const art = useMemo(() => {
    const h = hashSeed(seed)
    const r = rng(h)
    const [a, b, c] = PALETTES[h % PALETTES.length]
    return {
      a,
      b,
      c,
      sun: { x: 60 + r() * 280, y: 30 + r() * 30, r: 14 + r() * 16 },
      far: ridge(r, 80, 50),
      mid: ridge(r, 105, 40),
      near: ridge(r, 130, 30),
      stars: Array.from({ length: 14 }, () => ({ x: r() * 400, y: r() * 60, s: 0.6 + r() * 1.2 })),
    }
  }, [seed])
  return (
    <svg
      viewBox="0 0 400 160"
      preserveAspectRatio="xMidYMid slice"
      aria-hidden="true"
      focusable="false"
      className={cn("block h-full w-full", className)}
    >
      <defs>
        <linearGradient id={`sky-${uid}`} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor={art.a} stopOpacity="0.95" />
          <stop offset="100%" stopColor={art.b} stopOpacity="0.55" />
        </linearGradient>
        <linearGradient id={`shade-${uid}`} x1="0" y1="0" x2="0" y2="1">
          <stop offset="40%" stopColor="black" stopOpacity="0" />
          <stop offset="100%" stopColor="black" stopOpacity="0.55" />
        </linearGradient>
      </defs>
      <rect width="400" height="160" fill={`url(#sky-${uid})`} />
      {art.stars.map((s, i) => (
        <circle key={i} cx={s.x} cy={s.y} r={s.s} fill="white" opacity="0.5" />
      ))}
      <circle cx={art.sun.x} cy={art.sun.y} r={art.sun.r} fill="white" opacity="0.75" />
      <path d={art.far} fill={art.c} opacity="0.45" />
      <path d={art.mid} fill={art.a} opacity="0.6" />
      <path d={art.near} fill="black" opacity="0.35" />
      <rect width="400" height="160" fill={`url(#shade-${uid})`} />
    </svg>
  )
}
