/** Hero sahnesinin geometrisi (saf, deterministik): levha içerikleri, Türkiye nokta haritası, ışık dalları.
 * Koordinatlar: levha yüzü 200×200 SVG birimi ya da yüzde; harita 150×64; ışık sahnenin 100×100 kutusu. */

/** Sabit sözde rastgele (her çizimde aynı sahne). */
export const rnd = (n: number) => Math.abs(Math.sin(n * 12.9898) * 43758.5453) % 1
const sec = (v: number) => `${v.toFixed(2)}s`

/** 1 · Silikon: yongadan dört yana 6'şar devre izi. */
export function traces() {
  const out: { d: string; ex: number; ey: number; alt: boolean; delay: string }[] = []
  const turn = [
    (x: number, y: number) => [x, y],
    (x: number, y: number) => [200 - y, x],
    (x: number, y: number) => [200 - x, 200 - y],
    (x: number, y: number) => [y, 200 - x],
  ]
  turn.forEach((map) => {
    for (let k = 0; k < 6; k++) {
      const u = 76 + k * 9.6
      const o = 100 + (u - 100) * 1.7
      const pts = [map(u, 68), map(u, 50), map(o, 28), map(o, 10)]
      const i = out.length
      out.push({
        d: `M ${pts.map(([x, y]) => `${x.toFixed(1)} ${y.toFixed(1)}`).join(" L ")}`,
        ex: pts[3][0],
        ey: pts[3][1],
        alt: i % 2 === 1,
        delay: sec(-rnd(i + 3) * 2.2),
      })
    }
  })
  return out
}

export const cores = () => Array.from({ length: 16 }, (_, i) => sec(-rnd(i + 40) * 1.8))

/** 2 · Model Hub: 3×3 model kutusu; sırayla hizmete girer. */
export function modelCubes() {
  const heights = [10, 18, 13, 22, 15, 9, 17, 12, 20]
  const order = [0, 4, 8, 2, 6, 1, 5, 7, 3]
  return heights.map((h, n) => ({
    x: `${8 + (n % 3) * 32}%`,
    y: `${8 + Math.floor(n / 3) * 32}%`,
    h: `${h}px`,
    delay: sec(-order.indexOf(n) * 0.5),
  }))
}

/** 3 · Kurum bilgisi / RAG: akan dalgalar ve bilgi düğümleri. */
export function waves() {
  return Array.from({ length: 6 }, (_, w) => {
    const y0 = 30 + w * 28
    const amp = 12 + w * 2
    let d = `M -10 ${y0}`
    for (let x = 0; x <= 220; x += 20) d += ` Q ${x + 10} ${y0 + ((x / 20) % 2 ? amp : -amp)} ${x + 20} ${y0}`
    return { d, alt: w % 2 === 1, delay: sec(-w * 0.9), opacity: 0.55 + 0.06 * w }
  })
}

export const NODES = [
  [30, 42],
  [70, 18],
  [110, 58],
  [150, 30],
  [50, 114],
  [130, 142],
  [170, 98],
  [90, 170],
].map(([x, y], n) => ({ x, y, alt: n % 2 === 1, delay: sec(-n * 0.3) }))

/** 4 · Agent'lar: halka halinde ses çubukları, çevresinde robot agent ordusu. */
export function voiceBars() {
  return Array.from({ length: 18 }, (_, v) => {
    const a = (v / 18) * Math.PI * 2
    const h = 10 + 18 * Math.abs(Math.sin(v * 1.7))
    return {
      x: `${(50 + 13 * Math.cos(a)).toFixed(1)}%`,
      y: `${(50 + 13 * Math.sin(a)).toFixed(1)}%`,
      h: `${h.toFixed(0)}px`,
      delay: sec(-rnd(v + 90) * 1.2),
    }
  })
}

export function agents() {
  const out: { x: string; y: string; on: boolean; delay: string }[] = []
  for (let r = 0; r < 6; r++) {
    for (let c = 0; c < 6; c++) {
      const x = 11 + c * 15.6
      const y = 11 + r * 15.6
      if (Math.hypot(x - 50, y - 50) < 24) continue // ortada ses halkası
      out.push({ x: `${x}%`, y: `${y}%`, on: out.length % 3 === 0, delay: sec(-rnd(out.length + 7) * 1.4) })
    }
  }
  return out
}

/** Türkiye sınırı (boylam, enlem), elle sadeleştirilmiş; yalnızca dekoratif nokta haritası için. */
const TURKIYE: [number, number][] = [
  [26.0, 41.7], [26.6, 41.97], [27.5, 42.1], [28.0, 41.98], [29.0, 41.25], [29.9, 41.15], [31.3, 41.1],
  [32.2, 41.6], [33.3, 42.0], [34.7, 41.95], [35.2, 42.05], [35.9, 41.7], [36.6, 41.35], [37.5, 41.1],
  [38.4, 40.95], [39.5, 41.05], [40.3, 40.95], [41.5, 41.5], [42.5, 41.45], [43.4, 41.1], [43.6, 40.7],
  [43.7, 40.1], [44.4, 40.0], [44.8, 39.7], [44.4, 39.4], [44.2, 38.9], [44.4, 38.4], [44.3, 37.9],
  [44.8, 37.2], [44.2, 37.3], [43.4, 37.3], [42.8, 37.35], [42.2, 37.2], [41.2, 37.1], [40.2, 37.1],
  [39.2, 36.7], [38.2, 36.9], [37.1, 36.65], [36.7, 36.8], [36.6, 36.2], [36.2, 35.85], [35.9, 35.95],
  [36.2, 36.6], [35.6, 36.6], [34.7, 36.8], [34.0, 36.25], [33.0, 36.1], [32.3, 36.2], [31.6, 36.65],
  [30.6, 36.85], [30.4, 36.3], [29.6, 36.15], [28.9, 36.65], [28.2, 36.75], [27.4, 37.0], [27.2, 37.4],
  [27.0, 37.9], [26.3, 38.3], [26.8, 38.7], [26.7, 39.1], [26.2, 39.4], [26.1, 39.8], [26.15, 40.0],
  [26.7, 40.4], [26.0, 40.6], [26.1, 41.3],
] // prettier-ignore

export function insideTurkiye(lon: number, lat: number) {
  let inside = false
  for (let i = 0, j = TURKIYE.length - 1; i < TURKIYE.length; j = i++) {
    const [xi, yi] = TURKIYE[i]
    const [xj, yj] = TURKIYE[j]
    if (yi > lat !== yj > lat && lon < ((xj - xi) * (lat - yi)) / (yj - yi) + xi) inside = !inside
  }
  return inside
}

/** Eşit alanlı yaklaşık izdüşüm (enlem 39° kosinüsü) → 150×64 kutu. */
const project = (lon: number, lat: number) => [(lon - 25.6) * 0.777 * 10, (42.3 - lat) * 10] as const

/** Batıdan doğuya renk geçişi (0 → iris yeşili, 1 → iris moru). */
export const eastward = (lon: number) => Math.max(0, Math.min(1, (lon - 26) / 18.8))

export function mapDots() {
  const out: { x: number; y: number; t: number; twinkle: boolean; delay: string }[] = []
  for (let lat = 42.15; lat > 35.8; lat -= 0.27) {
    for (let lon = 25.9; lon < 44.9; lon += 0.27 / 0.777) {
      if (!insideTurkiye(lon, lat)) continue
      const [x, y] = project(lon, lat)
      const r = rnd(out.length + 300)
      out.push({ x, y, t: eastward(lon), twinkle: r > 0.7, delay: sec(-r * 3.2) })
    }
  }
  return out
}

/** Işığın çıktığı büyük şehirler: İstanbul, Ankara, İzmir, Antalya, Trabzon, Gaziantep. */
const CITIES: [number, number][] = [
  [29.0, 41.0],
  [32.85, 39.93],
  [27.14, 38.42],
  [30.7, 36.95],
  [39.7, 40.95],
  [37.38, 37.07],
]

export function hubs() {
  return CITIES.map(([lon, lat], n) => {
    const [x, y] = project(lon, lat)
    return { x, y, t: eastward(lon), delay: sec(-n * 0.47) }
  })
}

/** Harita kutusundaki noktanın sahnedeki yaklaşık yeri (harita eğik düzlemde, sahnenin alt şeridinde). */
const toScene = (x: number, y: number) => {
  const t = y / 64
  const scale = 0.86 + 0.14 * t
  return [50 + (4 + (92 * x) / 150 - 50) * scale, 84 + 22 * t] as const
}

/** Şehirlerden yukarı kıvrılıp yığının altında tek gövdede birleşen ışık dalları, ve aralarına katılan ince dallar. */
export function beams() {
  const J = [50, 70]
  const TOP = [50, 58]
  const f = (v: number) => v.toFixed(2)
  const branches = hubs().map((h, n) => {
    const [sx, sy] = toScene(h.x, h.y)
    return {
      d: `M ${f(sx)} ${f(sy)} C ${f(sx)} ${f(sy - 7)} ${f((sx + J[0]) / 2)} ${f(J[1] + 3)} ${J[0]} ${J[1]} L ${TOP[0]} ${TOP[1]}`,
      delay: sec(-n * 0.43),
    }
  })
  const twigs = Array.from({ length: 10 }, (_, g) => {
    const sx = 12 + rnd(g + 500) * 76
    const sy = 88 + rnd(g + 600) * 14
    const mx = (sx + J[0]) / 2 + (rnd(g + 700) - 0.5) * 10
    const my = (sy + J[1]) / 2 + 2
    return `M ${f(sx)} ${f(sy)} Q ${f(sx)} ${f(sy - 6)} ${f(mx)} ${f(my)}`
  })
  return { branches, twigs }
}
