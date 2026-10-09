import { useId, useMemo } from "react"
import { cn } from "cn"

import { hashSeed } from "./generated-art"

/**
 * Asistan kartı görseli (ADR-039): koleksiyonların manzarasından ayrışan, kimlikten türetilen düğüm / ağ deseni
 * (sinir ağı izlenimi). Aynı tohum hep aynı desen; tema grafik renkleri; dekoratif — ekran okuyucudan gizli.
 */
const PALETTES: [string, string][] = [
  ["var(--chart-1)", "var(--chart-2)"],
  ["var(--chart-2)", "var(--chart-4)"],
  ["var(--chart-4)", "var(--chart-1)"],
  ["var(--chart-5)", "var(--chart-2)"],
]

function rng(seed: number) {
  let s = seed || 1
  return () => {
    s ^= s << 13
    s ^= s >>> 17
    s ^= s << 5
    return ((s >>> 0) % 10_000) / 10_000
  }
}

export function AssistantArt({ seed, className }: { seed: string; className?: string }) {
  const uid = useId().replace(/:/g, "")
  const art = useMemo(() => {
    const h = hashSeed(`asistan:${seed}`)
    const r = rng(h)
    const nodes = Array.from({ length: 22 }, () => ({ x: r() * 400, y: r() * 160, r: 1.2 + r() * 2.6 }))
    const edges: [number, number][] = []
    nodes.forEach((a, i) =>
      nodes.forEach((b, j) => {
        if (j > i && Math.hypot(a.x - b.x, a.y - b.y) < 78) edges.push([i, j])
      })
    )
    return { nodes, edges, palette: PALETTES[h % PALETTES.length], glow: { x: 80 + r() * 240, y: 40 + r() * 80 } }
  }, [seed])
  const [a, b] = art.palette
  return (
    <svg
      viewBox="0 0 400 160"
      preserveAspectRatio="xMidYMid slice"
      aria-hidden="true"
      focusable="false"
      className={cn("block h-full w-full", className)}
    >
      <defs>
        <linearGradient id={`bg-${uid}`} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stopColor={a} stopOpacity="0.95" />
          <stop offset="100%" stopColor={b} stopOpacity="0.85" />
        </linearGradient>
        <radialGradient id={`glow-${uid}`}>
          <stop offset="0%" stopColor="white" stopOpacity="0.45" />
          <stop offset="100%" stopColor="white" stopOpacity="0" />
        </radialGradient>
        <linearGradient id={`shade-${uid}`} x1="0" y1="0" x2="0" y2="1">
          <stop offset="45%" stopColor="black" stopOpacity="0" />
          <stop offset="100%" stopColor="black" stopOpacity="0.55" />
        </linearGradient>
      </defs>
      <rect width="400" height="160" fill={`url(#bg-${uid})`} />
      <circle cx={art.glow.x} cy={art.glow.y} r="90" fill={`url(#glow-${uid})`} />
      {art.edges.map(([i, j], k) => (
        <line
          key={k}
          x1={art.nodes[i].x}
          y1={art.nodes[i].y}
          x2={art.nodes[j].x}
          y2={art.nodes[j].y}
          stroke="white"
          strokeOpacity="0.28"
          strokeWidth="0.8"
        />
      ))}
      {art.nodes.map((n, k) => (
        <circle key={k} cx={n.x} cy={n.y} r={n.r} fill="white" opacity="0.75" />
      ))}
      <rect width="400" height="160" fill={`url(#shade-${uid})`} />
    </svg>
  )
}
