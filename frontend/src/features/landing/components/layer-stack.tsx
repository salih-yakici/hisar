import { useEffect, useState } from "react"
import type { CSSProperties } from "react"
import { cn } from "cn"
import { useTranslation } from "react-i18next"

import { k } from "@/lib/i18n"

/** Karşılama hero'su: iş planındaki altı katman izometrik levhalar olarak, silikondan agent'a üst üste. Yığın kesik
 * çizgili saydam bir "sur kutusu"nun (kurumun sınırı) içinde durur. Soru yukarıdan girip katmanlardan geçerek veriye
 * iner, kaynak numaralı cevap geri çıkar; hiçbir şey kutunun dışına taşmaz. Katmanlar sırayla yükselir; alttaki
 * düğmeler (ya da levhanın üstüne gelmek) katmanı seçer ve açıklamasını gösterir. Azaltılmış harekette durağan.
 * SVG dekoratif; anlamı figcaption ve düğmeler taşır. */
const CX = 248
const W = 178 // levhanın yarı genişliği
const H = 44 // yarı yüksekliği (izometrik basıklık)
const T = 12 // kalınlık
const TOP = 128 // en üst levhanın merkezi
const GAP = 72
const BOX_W = W + 34
const BOX_H = (BOX_W * H) / W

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
const BOTTOM = yOf(LAYERS.length - 1)
const diamond = (y: number, w = W, h = H) => `M ${CX - w} ${y} L ${CX} ${y - h} L ${CX + w} ${y} L ${CX} ${y + h} Z`
const BOX_TOP = TOP - 40
const BOX_BASE = BOTTOM + 22
const ENTRY = 26
const DOWN = `M ${CX} ${ENTRY} L ${CX} ${BOTTOM}`
const UP = `M ${CX} ${BOTTOM} L ${CX} ${ENTRY}`

const motion = (path: string, delay: number): CSSProperties => ({
  offsetPath: `path('${path}')`,
  animation: `stack-travel 6s ease-in-out ${delay}s infinite`,
})

export function LayerStack() {
  const { t } = useTranslation()
  const [active, setActive] = useState(0)
  const [held, setHeld] = useState(false)
  useEffect(() => {
    if (held || window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) return
    const id = window.setInterval(() => setActive((i) => (i + 1) % LAYERS.length), 1800)
    return () => window.clearInterval(id)
  }, [held])
  const current = LAYERS[active]
  const select = (i: number) => (setActive(i), setHeld(true))

  return (
    <figure className="relative mx-auto flex w-full max-w-[640px] flex-col gap-3">
      <svg viewBox="0 0 640 610" className="h-auto w-full overflow-visible" aria-hidden="true" focusable="false">
        <defs>
          <radialGradient id="yigin-isik" cx="50%" cy="50%" r="50%">
            <stop offset="0%" stopColor="var(--primary)" stopOpacity="0.45" />
            <stop offset="100%" stopColor="var(--primary)" stopOpacity="0" />
          </radialGradient>
          <pattern id="yigin-izgara" width="24" height="24" patternUnits="userSpaceOnUse">
            <path d="M 24 0 L 0 0 0 24" className="fill-none stroke-muted-foreground" strokeOpacity="0.12" />
          </pattern>
        </defs>

        <rect width="640" height="610" fill="url(#yigin-izgara)" />
        {/* Zemin ışığı */}
        <ellipse cx={CX} cy={BOX_BASE + 18} rx={W + 30} ry={44} fill="url(#yigin-isik)" className="stack-breathe" />

        {/* Sur kutusu: kurumun sınırı (arka kenarlar) */}
        <path
          d={diamond(BOX_BASE, BOX_W, BOX_H)}
          className="fill-primary/[0.05] stroke-primary/50"
          strokeWidth={1.5}
          strokeDasharray="5 6"
        />
        <line
          x1={CX}
          y1={BOX_TOP - BOX_H}
          x2={CX}
          y2={BOX_BASE - BOX_H}
          className="stroke-primary/25"
          strokeDasharray="5 6"
        />

        {/* Giriş noktası ve iniş çizgisi */}
        <line
          x1={CX}
          y1={ENTRY}
          x2={CX}
          y2={TOP}
          className="stroke-primary/60"
          strokeWidth={1.5}
          strokeDasharray="3 5"
        />
        <circle cx={CX} cy={ENTRY} r={7} className="fill-primary" />
        <circle cx={CX} cy={ENTRY} r={13} className="stack-breathe fill-primary/30" />

        {/* Levhalar: aşağıdan yukarıya çizilir, üstteki öndekini örter */}
        {LAYERS.map((_, idx) => LAYERS.length - 1 - idx).map((i) => {
          const l = LAYERS[i]
          const y = yOf(i)
          const on = i === active
          return (
            <g
              key={l.n}
              className="cursor-pointer transition-transform duration-300"
              style={{ transform: `translateY(${on ? -10 : 0}px)` }}
              onMouseEnter={() => select(i)}
              onMouseLeave={() => setHeld(false)}
            >
              <path
                d={`M ${CX - W} ${y} L ${CX} ${y + H} L ${CX} ${y + H + T} L ${CX - W} ${y + T} Z`}
                className={on ? "fill-primary/70" : "fill-primary/20"}
              />
              <path
                d={`M ${CX + W} ${y} L ${CX} ${y + H} L ${CX} ${y + H + T} L ${CX + W} ${y + T} Z`}
                className={on ? "fill-primary/50" : "fill-primary/10"}
              />
              <path
                d={diamond(y)}
                className={cn(
                  "transition-[fill] duration-300",
                  on ? "fill-primary stroke-primary" : "fill-card stroke-primary/45"
                )}
                strokeWidth={1.5}
                strokeLinejoin="round"
              />
              <text
                x={CX}
                y={y + 5}
                textAnchor="middle"
                className={cn(
                  "font-sans text-[15px] font-semibold tracking-wide uppercase",
                  on ? "fill-primary-foreground" : "fill-foreground"
                )}
              >
                {t(l.name)}
              </text>
            </g>
          )
        })}

        {/* Sur kutusu: ön kenarlar ve üst çerçeve */}
        {[CX - BOX_W, CX + BOX_W].map((x) => (
          <line
            key={x}
            x1={x}
            y1={BOX_TOP}
            x2={x}
            y2={BOX_BASE}
            className="stroke-primary/50"
            strokeWidth={1.5}
            strokeDasharray="5 6"
          />
        ))}
        <line
          x1={CX}
          y1={BOX_TOP + BOX_H}
          x2={CX}
          y2={BOX_BASE + BOX_H}
          className="stroke-primary/30"
          strokeDasharray="5 6"
        />
        <path
          d={diamond(BOX_TOP, BOX_W, BOX_H)}
          className="fill-none stroke-primary/50"
          strokeWidth={1.5}
          strokeDasharray="5 6"
        />
        <text
          x={CX - BOX_W - 10}
          y={(BOX_TOP + BOX_BASE) / 2}
          textAnchor="middle"
          transform={`rotate(-90 ${CX - BOX_W - 10} ${(BOX_TOP + BOX_BASE) / 2})`}
          className="fill-primary font-mono text-[11px] tracking-widest uppercase"
        >
          {t("Kurumun sınırı")}
        </text>

        {/* Soru iner, kaynaklı cevap çıkar */}
        {[0, 3].map((d) => (
          <circle
            key={`s${d}`}
            r={6}
            className="stack-moving fill-primary stroke-background"
            strokeWidth={2}
            style={motion(DOWN, d)}
          />
        ))}
        {[0, 3].map((d) => (
          <g key={`c${d}`} className="stack-moving" style={motion(UP, d + 2.8)}>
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

        {/* Sağdaki katman etiketleri */}
        {LAYERS.map((l, i) => {
          const on = i === active
          return (
            <g key={l.n} className="cursor-pointer" onMouseEnter={() => select(i)} onMouseLeave={() => setHeld(false)}>
              <line
                x1={CX + W + 10}
                y1={yOf(i)}
                x2={CX + W + 36}
                y2={yOf(i)}
                className={on ? "stroke-primary" : "stroke-border"}
                strokeWidth={1.5}
              />
              <text
                x={CX + W + 46}
                y={yOf(i) + 5}
                className={cn(
                  "font-mono text-[14px] tracking-widest uppercase",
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
          y={602}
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
          "Hisar'ın altı katmanı üst üste: silikon, Model Hub, Inference, RAGaaS, çerçeve ve agent'lar; hepsi kurumun sınırını gösteren bir kutunun içinde. Soru yukarıdan girip katmanlardan geçerek veriye iner, cevap kaynak numarasıyla döner; hiçbir şey sınırın dışına çıkmaz."
        )}
      </figcaption>
    </figure>
  )
}
