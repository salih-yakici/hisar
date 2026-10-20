import { useEffect, useState } from "react"
import type { CSSProperties } from "react"
import { cn } from "cn"
import { useTranslation } from "react-i18next"

import { k } from "@/lib/i18n"

/** Hisar yıldız kalesi (karşılama hero'su): yukarıdan bakılan altı burçlu kale. Her burç platformun bir katmanı
 * (iş planındaki altı tuğla); avluda kurumun verisi, çevresinde dönen GPU halkası. İstekler sol kapıdan girip
 * çekirdeğe ulaşır, cevap kaynak numarasıyla sağ kapıdan çıkar; dışarı sızmaya çalışan veri surda durur. Burçlar
 * sırayla yanar; alttaki düğmeler (ya da burcun üstüne gelmek) katmanı seçer ve açıklamasını gösterir. Azaltılmış
 * harekette çizim durağandır. SVG dekoratif; anlamı figcaption ve düğmeler taşır. */
const CX = 320
const CY = 236
const R_CURTAIN = 112
const R_FLANK = 134
const R_TIP = 182
const R_LABEL = 212

const BASTIONS = [
  { angle: 180, n: "5", name: k("Çerçeve"), detail: k("kimlik · kota · KVKK") },
  { angle: 240, n: "6", name: k("Agent'lar"), detail: k("harness · şablon · MCP") },
  { angle: 300, n: "3", name: k("Inference"), detail: k("OpenAI uyumlu API") },
  { angle: 0, n: "2", name: k("Model Hub"), detail: k("Qwen · embedding") },
  { angle: 60, n: "1", name: k("Silikon"), detail: k("H200 · GPU havuzu") },
  { angle: 120, n: "4", name: "RAGaaS", detail: k("doküman · kaynaklı cevap") },
] as const
const DESCRIPTIONS: Record<string, string> = {
  "1": k("Bulutpark veri merkezinde H200 GPU'lar; bütün modeller burada çalışır."),
  "2": k("Hazır modeller: Qwen ana model, embedding, reranker ve guardrail."),
  "3": k("OpenAI uyumlu tek API; serverless, token başına. Kodun değişmeden çalışır."),
  "4": k("Kurumun dokümanlarıyla arama; her cevap kaynak numarasıyla."),
  "5": k("Kimlik, kota, maliyet, denetim kaydı ve KVKK maskeleme bütün servisleri sarar."),
  "6": k("Kendi agent'ını tasarla: şablonlar, MCP ile sistem bağlantısı, onaylı yazma, otonom görevler."),
}

const rad = (deg: number) => (deg * Math.PI) / 180
const at = (r: number, deg: number) => [CX + r * Math.cos(rad(deg)), CY + r * Math.sin(rad(deg))] as const
const pt = ([x, y]: readonly [number, number]) => `${x.toFixed(1)} ${y.toFixed(1)}`

function bastion(a: number) {
  // Gerçek burç: perdeden dışa yan duvar (flank), sonra uca giden yüzler (face) — geniş ok başı
  return [at(R_CURTAIN, a - 24), at(R_FLANK, a - 17), at(R_TIP, a), at(R_FLANK, a + 17), at(R_CURTAIN, a + 24)]
}
function outline(scale = 1) {
  const pts = BASTIONS.slice()
    .sort((x, y) => x.angle - y.angle)
    .flatMap((b) => bastion(b.angle))
    .map(([x, y]) => [CX + (x - CX) * scale, CY + (y - CY) * scale] as const)
  return `M ${pts.map(pt).join(" L ")} Z`
}

const GATE_IN = at(R_CURTAIN, 210)
const GATE_OUT = at(R_CURTAIN, 330)
const REQUEST = `M -12 118 C 90 118 160 ${GATE_IN[1] - 14} ${pt(GATE_IN)} S ${CX - 34} ${CY - 18} ${CX} ${CY}`
const ANSWER = `M ${CX} ${CY} C ${CX + 34} ${CY - 18} ${GATE_OUT[0] - 40} ${GATE_OUT[1] + 6} ${pt(GATE_OUT)} S 560 118 652 118`
const LEAK_WALL = at(R_CURTAIN - 6, 90)

const motion = (path: string, delay: number, name: string): CSSProperties => ({
  offsetPath: `path('${path}')`,
  animation: `${name} 6s ease-in-out ${delay}s infinite`,
})

export function Citadel() {
  const { t } = useTranslation()
  const [active, setActive] = useState(0)
  const [held, setHeld] = useState(false)
  useEffect(() => {
    if (held || window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) return
    const id = window.setInterval(() => setActive((i) => (i + 1) % BASTIONS.length), 1800)
    return () => window.clearInterval(id)
  }, [held])
  const current = BASTIONS[active]

  return (
    <figure className="relative mx-auto flex w-full max-w-[640px] flex-col gap-3">
      <svg viewBox="0 0 640 476" className="h-auto w-full overflow-visible" aria-hidden="true" focusable="false">
        <defs>
          <pattern id="kale-izgara" width="16" height="16" patternUnits="userSpaceOnUse">
            <circle cx="1" cy="1" r="1" className="fill-muted-foreground" opacity="0.25" />
          </pattern>
          <radialGradient id="kale-maske-g" cx="50%" cy="50%" r="50%">
            <stop offset="55%" stopColor="white" stopOpacity="1" />
            <stop offset="100%" stopColor="white" stopOpacity="0" />
          </radialGradient>
          <mask id="kale-maske">
            <rect width="640" height="476" fill="url(#kale-maske-g)" />
          </mask>
          <radialGradient id="kale-cekirdek" cx="50%" cy="50%" r="50%">
            <stop offset="0%" stopColor="var(--primary)" stopOpacity="0.8" />
            <stop offset="100%" stopColor="var(--primary)" stopOpacity="0" />
          </radialGradient>
        </defs>

        {/* Dış dünya: noktalı ızgara */}
        <rect width="640" height="476" fill="url(#kale-izgara)" mask="url(#kale-maske)" />

        {/* Hendek */}
        <path
          d={outline(1.13)}
          className="fill-primary/[0.06] stroke-primary/40"
          strokeWidth={1.5}
          strokeDasharray="2 6"
        />

        {/* Surlar ve burçlar */}
        <path d={outline()} className="fill-card stroke-foreground/70" strokeWidth={3} strokeLinejoin="round" />
        <path
          d={outline(0.9)}
          className="fill-none stroke-muted-foreground/40"
          strokeWidth={1}
          strokeDasharray="4 4"
          strokeLinejoin="round"
        />
        {BASTIONS.map((b, i) => (
          <path
            key={b.n}
            d={`M ${bastion(b.angle).map(pt).join(" L ")} Z`}
            className={cn(
              "cursor-pointer transition-[fill,stroke] duration-300",
              i === active ? "fill-primary/20 stroke-primary" : "fill-transparent stroke-transparent"
            )}
            strokeWidth={2}
            strokeLinejoin="round"
            onMouseEnter={() => (setActive(i), setHeld(true))}
            onMouseLeave={() => setHeld(false)}
          />
        ))}
        {/* Gözetleme kuleleri (burç uçlarında) */}
        {BASTIONS.map((b, i) => {
          const [x, y] = at(R_TIP - 14, b.angle)
          return (
            <circle
              key={b.n}
              cx={x}
              cy={y}
              r={4.5}
              className={cn(
                i === active ? "fill-primary" : "fill-muted-foreground/50",
                "transition-[fill] duration-300"
              )}
            />
          )
        })}
        {/* Avlu */}
        <circle cx={CX} cy={CY} r={R_CURTAIN - 20} className="fill-secondary/60 stroke-border" strokeWidth={1} />

        {/* GPU halkası (silikon) */}
        <g className="citadel-spin" style={{ transformOrigin: `${CX}px ${CY}px`, transformBox: "view-box" }}>
          {Array.from({ length: 16 }, (_, i) => {
            const [x, y] = at(66, i * 22.5)
            return (
              <rect
                key={i}
                x={x - 4}
                y={y - 4}
                width={8}
                height={8}
                rx={1.5}
                transform={`rotate(${i * 22.5} ${x} ${y})`}
                className={cn(active === 4 ? "fill-primary" : "fill-primary/35", "transition-[fill] duration-300")}
              />
            )
          })}
        </g>

        {/* Çekirdek: veri */}
        <circle cx={CX} cy={CY} r={70} fill="url(#kale-cekirdek)" className="citadel-breathe" />
        <circle cx={CX} cy={CY} r={38} className="fill-primary" />
        <text x={CX} y={CY - 2} textAnchor="middle" className="fill-primary-foreground font-sans text-[14px] font-bold">
          {t("Verin")}
        </text>
        <text x={CX} y={CY + 13} textAnchor="middle" className="fill-primary-foreground/80 font-mono text-[8.5px]">
          {t("Türkiye'de")}
        </text>

        {/* Kapılar */}
        {[GATE_IN, GATE_OUT].map(([x, y]) => (
          <rect
            key={x}
            x={x - 9}
            y={y - 9}
            width={18}
            height={18}
            rx={4}
            className="fill-background stroke-primary"
            strokeWidth={2}
          />
        ))}

        {/* İstek, cevap, durdurulan sızıntı */}
        <path d={REQUEST} className="fill-none stroke-primary/60" strokeWidth={1.75} strokeDasharray="4 5" />
        <path d={ANSWER} className="fill-none stroke-primary/60" strokeWidth={1.75} strokeDasharray="4 5" />
        {[0, 2, 4].map((d) => (
          <circle
            key={`r${d}`}
            r={5.5}
            className="citadel-moving fill-primary"
            style={motion(REQUEST, d, "citadel-travel")}
          />
        ))}
        {[0, 2, 4].map((d) => (
          <g key={`a${d}`} className="citadel-moving" style={motion(ANSWER, d + 2.7, "citadel-travel")}>
            <rect
              x={-13}
              y={-10}
              width={26}
              height={20}
              rx={5}
              className="fill-card stroke-primary"
              strokeWidth={1.5}
            />
            <text y={4} textAnchor="middle" className="fill-primary font-mono text-[10px] font-semibold">
              [1]
            </text>
          </g>
        ))}
        <circle
          r={4}
          className="citadel-moving fill-muted-foreground"
          style={motion(`M ${CX} ${CY + 40} L ${pt(LEAK_WALL)}`, 1, "citadel-leak")}
        />
        <circle
          cx={LEAK_WALL[0]}
          cy={LEAK_WALL[1] + 6}
          r={10}
          className="citadel-block fill-none stroke-primary"
          strokeWidth={2}
        />

        {/* Burç etiketleri */}
        {BASTIONS.map((b, i) => {
          const [x, y] = at(R_LABEL, b.angle)
          const c = Math.cos(rad(b.angle))
          const anchor = c > 0.3 ? "start" : c < -0.3 ? "end" : "middle"
          return (
            <g key={b.n} className="transition-opacity duration-300" opacity={i === active ? 1 : 0.75}>
              <text
                x={x}
                y={y - 2}
                textAnchor={anchor}
                className={cn("font-sans text-[15px] font-semibold", i === active ? "fill-primary" : "fill-foreground")}
              >
                {t(b.name)}
              </text>
              <text x={x} y={y + 15} textAnchor={anchor} className="fill-muted-foreground font-sans text-[12px]">
                {t(b.detail)}
              </text>
            </g>
          )
        })}

        {/* Kenar etiketleri */}
        <text x={8} y={100} className="fill-foreground font-sans text-[14px] font-semibold">
          {t("Soru")}
        </text>
        <text x={632} y={100} textAnchor="end" className="fill-foreground font-sans text-[14px] font-semibold">
          {t("Kaynaklı cevap")}
        </text>
        <text x={CX} y={466} textAnchor="middle" className="fill-muted-foreground font-sans text-[12.5px]">
          {t("veri surların dışına çıkmaz")}
        </text>
      </svg>

      <div className="flex flex-col gap-3 px-1">
        <div className="flex flex-wrap justify-center gap-1.5" role="group" aria-label={t("Platform katmanları")}>
          {BASTIONS.map((b, i) => (
            <button
              key={b.n}
              type="button"
              aria-pressed={i === active}
              onClick={() => (setActive(i), setHeld(true))}
              onFocus={() => (setActive(i), setHeld(true))}
              onBlur={() => setHeld(false)}
              className={cn(
                "h-7 rounded-full border px-3 text-xs font-medium transition-[background-color,color,border-color] duration-150 outline-none focus-visible:ring-3 focus-visible:ring-ring/50",
                i === active
                  ? "border-primary bg-primary text-primary-foreground"
                  : "bg-card text-muted-foreground hover:text-foreground"
              )}
            >
              {t(b.name)}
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
          "Hisar yıldız kale olarak: altı burç platformun altı katmanı (silikon, Model Hub, Inference, RAGaaS, çerçeve ve agent'lar), avluda kurumun verisi. Soru kapıdan girip veriye ulaşır, cevap kaynak numarasıyla döner; veri surların dışına çıkmaz."
        )}
      </figcaption>
    </figure>
  )
}
