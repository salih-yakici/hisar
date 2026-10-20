import { useEffect, useState } from "react"
import type { CSSProperties } from "react"
import { cn } from "cn"
import { useTranslation } from "react-i18next"

import { k } from "@/lib/i18n"

/** Karşılama hero'su — katman sarmalı: iş planının altı katmanı dönen bir DNA sarmalının altı basamağı (her basamak
 * bir katman, eşit değerde). Sarmal, kesik çizgili "kurumun sınırı" içinde döner; soru yukarıdan iner, kaynak numaralı
 * cevap geri çıkar. Basamaklar sırayla yanar; alttaki düğmeler (ya da basamağın üstüne gelmek) katmanı seçer ve
 * açıklamasını gösterir. Azaltılmış harekette sarmal durur. SVG dekoratif; anlamı figcaption ve düğmeler taşır. */
const CX = 250
const AMP = 150 // sarmalın yarı genişliği
const TOP = 112
const GAP = 76
const SPAN_TOP = TOP - 46
const SPAN_BOTTOM = TOP + 5 * GAP + 46
const TURN = (2 * Math.PI * 1.15) / (SPAN_BOTTOM - SPAN_TOP) // y başına açı
const SPEED = 0.45 // radyan / saniye

/** Yukarıdan aşağı (kurum en üstten bağlanır). */
const LAYERS = [
  { n: "6", name: k("Agent'lar"), tag: k("Otonomi") },
  { n: "5", name: k("Çerçeve"), tag: k("Kontrol") },
  { n: "4", name: "RAGaaS", tag: k("Bilgi") },
  { n: "3", name: k("Inference"), tag: k("Zekâ") },
  { n: "2", name: k("Model Hub"), tag: k("Modeller") },
  { n: "1", name: k("Silikon"), tag: k("İşlem gücü") },
] as const
const DESCRIPTIONS: Record<string, string> = {
  "1": k("Bulutpark veri merkezinde H200 GPU'lar; bütün modeller burada çalışır."),
  "2": k("Hazır modeller: Qwen ana model, embedding, reranker ve guardrail."),
  "3": k("OpenAI uyumlu tek API; serverless, token başına. Kodun değişmeden çalışır."),
  "4": k("Kurumun dokümanlarıyla arama; her cevap kaynak numarasıyla."),
  "5": k("Kimlik, kota, maliyet, denetim kaydı ve KVKK maskeleme bütün servisleri sarar."),
  "6": k("Kendi agent'ını tasarla: şablonlar, MCP ile sistem bağlantısı, onaylı yazma, otonom görevler."),
}

const yOf = (i: number) => TOP + i * GAP
const BOX_X = CX - AMP - 40
const BOX_W = 2 * (AMP + 40)
const ENTRY = 30
const DOWN = `M ${CX} ${ENTRY} L ${CX} ${yOf(5)}`
const UP = `M ${CX} ${yOf(5)} L ${CX} ${ENTRY}`
const motion = (path: string, delay: number): CSSProperties => ({
  offsetPath: `path('${path}')`,
  animation: `helix-travel 6s ease-in-out ${delay}s infinite`,
})

/** Bir ipliğin ön (derinlik > 0) ve arka parçaları; ön parça kalın ve parlak çizilir. */
function strand(phase: number, offset: number) {
  let front = ""
  let back = ""
  let prev: boolean | null = null
  for (let y = SPAN_TOP; y <= SPAN_BOTTOM; y += 4) {
    const a = TURN * (y - SPAN_TOP) + phase + offset
    const x = (CX + AMP * Math.sin(a)).toFixed(1)
    const isFront = Math.cos(a) > 0
    const cmd = prev === isFront ? "L" : "M"
    if (isFront) front += `${cmd} ${x} ${y} `
    else back += `${cmd} ${x} ${y} `
    if (prev !== null && prev !== isFront) {
      // kesintisiz görünsün: geçiş noktası iki parçada da
      if (isFront) back += `L ${x} ${y} `
      else front += `L ${x} ${y} `
    }
    prev = isFront
  }
  return { front, back }
}

function useHelixPhase() {
  const [phase, setPhase] = useState(0.6)
  useEffect(() => {
    if (window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) return
    let raf = 0
    let last = performance.now()
    const tick = (now: number) => {
      if (now - last > 33) {
        setPhase((p) => (p + (SPEED * (now - last)) / 1000) % (2 * Math.PI))
        last = now
      }
      raf = requestAnimationFrame(tick)
    }
    raf = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(raf)
  }, [])
  return phase
}

export function LayerHelix() {
  const { t } = useTranslation()
  const phase = useHelixPhase()
  const [active, setActive] = useState(0)
  const [held, setHeld] = useState(false)
  useEffect(() => {
    if (held || window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) return
    const id = window.setInterval(() => setActive((i) => (i + 1) % LAYERS.length), 1800)
    return () => window.clearInterval(id)
  }, [held])
  const current = LAYERS[active]
  const select = (i: number) => (setActive(i), setHeld(true))
  const a = strand(phase, 0)
  const b = strand(phase, Math.PI)

  return (
    <figure className="relative mx-auto flex w-full max-w-[640px] flex-col gap-3">
      <svg viewBox="0 0 640 600" className="h-auto w-full overflow-visible" aria-hidden="true" focusable="false">
        <defs>
          <pattern id="sarmal-izgara" width="24" height="24" patternUnits="userSpaceOnUse">
            <path d="M 24 0 L 0 0 0 24" className="fill-none stroke-muted-foreground" strokeOpacity="0.1" />
          </pattern>
          <radialGradient id="sarmal-isik" cx="50%" cy="50%" r="50%">
            <stop offset="0%" stopColor="var(--primary)" stopOpacity="0.4" />
            <stop offset="100%" stopColor="var(--primary)" stopOpacity="0" />
          </radialGradient>
        </defs>
        <rect width="640" height="600" fill="url(#sarmal-izgara)" />
        <ellipse
          cx={CX}
          cy={SPAN_BOTTOM + 20}
          rx={AMP + 30}
          ry={30}
          fill="url(#sarmal-isik)"
          className="helix-breathe"
        />

        {/* Kurumun sınırı */}
        <rect
          x={BOX_X}
          y={SPAN_TOP - 24}
          width={BOX_W}
          height={SPAN_BOTTOM - SPAN_TOP + 48}
          rx={28}
          className="fill-primary/[0.03] stroke-primary/45"
          strokeWidth={1.5}
          strokeDasharray="5 6"
        />
        <text
          x={BOX_X - 10}
          y={(SPAN_TOP + SPAN_BOTTOM) / 2}
          textAnchor="middle"
          transform={`rotate(-90 ${BOX_X - 10} ${(SPAN_TOP + SPAN_BOTTOM) / 2})`}
          className="fill-primary font-mono text-[11px] tracking-widest uppercase"
        >
          {t("Kurumun sınırı")}
        </text>

        {/* Giriş */}
        <line
          x1={CX}
          y1={ENTRY}
          x2={CX}
          y2={SPAN_TOP - 24}
          className="stroke-primary/60"
          strokeWidth={1.5}
          strokeDasharray="3 5"
        />
        <circle cx={CX} cy={ENTRY} r={13} className="helix-breathe fill-primary/30" />
        <circle cx={CX} cy={ENTRY} r={7} className="fill-primary" />

        {/* Arka iplikler */}
        <path d={a.back} className="fill-none stroke-primary/25" strokeWidth={3} strokeLinecap="round" />
        <path d={b.back} className="fill-none stroke-primary/25" strokeWidth={3} strokeLinecap="round" />

        {/* Basamaklar */}
        {LAYERS.map((l, i) => {
          const y = yOf(i)
          const ang = TURN * (y - SPAN_TOP) + phase
          const x1 = CX + AMP * Math.sin(ang)
          const x2 = CX + AMP * Math.sin(ang + Math.PI)
          const on = i === active
          return (
            <g key={l.n} className="cursor-pointer" onMouseEnter={() => select(i)} onMouseLeave={() => setHeld(false)}>
              <line
                x1={x1}
                y1={y}
                x2={x2}
                y2={y}
                className={on ? "stroke-primary" : "stroke-primary/35"}
                strokeWidth={on ? 3 : 2}
              />
              {[x1, x2].map((x, j) => (
                <circle
                  key={j}
                  cx={x}
                  cy={y}
                  r={Math.cos(ang + j * Math.PI) > 0 ? 6 : 4}
                  className={
                    on ? "fill-primary" : Math.cos(ang + j * Math.PI) > 0 ? "fill-primary/80" : "fill-primary/30"
                  }
                />
              ))}
            </g>
          )
        })}

        {/* Ön iplikler */}
        <path d={a.front} className="fill-none stroke-primary" strokeWidth={4} strokeLinecap="round" />
        <path d={b.front} className="fill-none stroke-primary/70" strokeWidth={4} strokeLinecap="round" />

        {/* Soru iner, kaynaklı cevap çıkar */}
        {[0, 3].map((d) => (
          <circle
            key={`s${d}`}
            r={6}
            className="helix-moving fill-primary stroke-background"
            strokeWidth={2}
            style={motion(DOWN, d)}
          />
        ))}
        {[0, 3].map((d) => (
          <g key={`c${d}`} className="helix-moving" style={motion(UP, d + 2.8)}>
            <rect
              x={-14}
              y={-11}
              width={28}
              height={22}
              rx={6}
              className="fill-card stroke-primary"
              strokeWidth={1.5}
            />
            <text y={4} textAnchor="middle" className="fill-primary font-mono text-[10.5px] font-semibold">
              [1]
            </text>
          </g>
        ))}

        {/* Katman adları (basamağın ortasında) ve sağdaki etiketler */}
        {LAYERS.map((l, i) => {
          const y = yOf(i)
          const on = i === active
          const label = t(l.name)
          const w = label.length * 9.5 + 26
          return (
            <g key={l.n} className="cursor-pointer" onMouseEnter={() => select(i)} onMouseLeave={() => setHeld(false)}>
              <rect
                x={CX - w / 2}
                y={y - 14}
                width={w}
                height={28}
                rx={14}
                className={cn(
                  "transition-[fill,stroke] duration-300",
                  on ? "fill-primary stroke-primary" : "fill-card stroke-primary/40"
                )}
                strokeWidth={1.5}
              />
              <text
                x={CX}
                y={y + 5}
                textAnchor="middle"
                className={cn(
                  "font-sans text-[13.5px] font-semibold tracking-wide uppercase",
                  on ? "fill-primary-foreground" : "fill-foreground"
                )}
              >
                {label}
              </text>
              <line
                x1={BOX_X + BOX_W + 8}
                y1={y}
                x2={BOX_X + BOX_W + 30}
                y2={y}
                className={on ? "stroke-primary" : "stroke-border"}
                strokeWidth={1.5}
              />
              <text
                x={BOX_X + BOX_W + 38}
                y={y + 5}
                className={cn(
                  "font-mono text-[13px] tracking-widest uppercase",
                  on ? "fill-primary font-semibold" : "fill-muted-foreground"
                )}
              >
                {`0${l.n} / ${t(l.tag)}`}
              </text>
            </g>
          )
        })}

        <text
          x={320}
          y={592}
          textAnchor="middle"
          className="fill-muted-foreground font-mono text-[12px] tracking-widest uppercase"
        >
          {t("Silikondan agent'a, hepsi sınırlarınızın içinde")}
        </text>
      </svg>

      <div className="flex flex-col gap-3 px-1">
        <div className="flex flex-wrap justify-center gap-1.5" role="group" aria-label={t("Platform katmanları")}>
          {LAYERS.map((l, i) => (
            <button
              key={l.n}
              type="button"
              aria-pressed={i === active}
              onClick={() => select(i)}
              onFocus={() => select(i)}
              onBlur={() => setHeld(false)}
              className={cn(
                "h-7 rounded-full border px-3 text-xs font-medium transition-[background-color,color,border-color] duration-150 outline-none focus-visible:ring-3 focus-visible:ring-ring/50",
                i === active
                  ? "border-primary bg-primary text-primary-foreground"
                  : "bg-card text-muted-foreground hover:text-foreground"
              )}
            >
              {t(l.name)}
            </button>
          ))}
        </div>
        <p className="min-h-10 text-center text-sm text-muted-foreground">
          <span className="font-mono text-xs text-primary">{t("Katman {{n}}", { n: current.n })}</span>
          {" · "}
          {t(DESCRIPTIONS[current.n])}
        </p>
      </div>
      <figcaption className="sr-only">
        {t(
          "Hisar'ın altı katmanı dönen bir sarmalın basamakları: silikon, Model Hub, Inference, RAGaaS, çerçeve ve agent'lar; hepsi kurumun sınırını gösteren bir çerçevenin içinde. Soru yukarıdan girip katmanlardan geçerek veriye iner, cevap kaynak numarasıyla döner; hiçbir şey sınırın dışına çıkmaz."
        )}
      </figcaption>
    </figure>
  )
}
