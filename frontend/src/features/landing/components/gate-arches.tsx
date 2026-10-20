import { useEffect, useState } from "react"
import type { CSSProperties } from "react"
import { cn } from "cn"
import { useTranslation } from "react-i18next"

import { k } from "@/lib/i18n"

/** Karşılama hero'su — "Hisar'ın kapısı": iş planının altı katmanı iç içe altı sivri kemer (önden, düz çizim). Her
 * katmanın adı kendi kemerinin tepesinde, kitabe gibi; en içte kurumun verisi. Soru zeminden kapıya girer, bütün
 * kemerlerin altından geçip veriye ulaşır; kaynak numaralı cevap öbür yandan çıkar. Kemerler sırayla yanar; alttaki
 * düğmeler (ya da kemerin üstüne gelmek) katmanı seçer ve açıklamasını gösterir. Azaltılmış harekette durağan. SVG
 * dekoratif; anlamı figcaption ve düğmeler taşır. */
const CX = 320
const GROUND = 456 // zemin
const SPRING = 380 // kemerlerin başladığı yükseklik
const ROUND = 1.6 // yarıçap / yarı açıklık: 1'den büyükçe sivri kemer

/** İçten dışa: veri çekirdeğe en yakın katmandan kurumun bağlandığı katmana. */
const LAYERS = [
  { n: "1", name: k("Silikon"), w: 60 },
  { n: "2", name: k("Model Hub"), w: 95 },
  { n: "3", name: k("Inference"), w: 130 },
  { n: "4", name: "RAGaaS", w: 165 },
  { n: "5", name: k("Çerçeve"), w: 200 },
  { n: "6", name: k("Agent'lar"), w: 235 },
] as const
const DESCRIPTIONS: Record<string, string> = {
  "1": k("Bulutpark veri merkezinde H200 GPU'lar; bütün modeller burada çalışır."),
  "2": k("Hazır modeller: Qwen ana model, embedding, reranker ve guardrail."),
  "3": k("OpenAI uyumlu tek API; serverless, token başına. Kodun değişmeden çalışır."),
  "4": k("Kurumun dokümanlarıyla arama; her cevap kaynak numarasıyla."),
  "5": k("Kimlik, kota, maliyet, denetim kaydı ve KVKK maskeleme bütün servisleri sarar."),
  "6": k("Kendi agent'ını tasarla: şablonlar, MCP ile sistem bağlantısı, onaylı yazma, otonom görevler."),
}

const apex = (w: number) => SPRING - Math.sqrt(2 * ROUND * w * w - w * w)
function arch(w: number) {
  const r = ROUND * w
  return `M ${CX - w} ${GROUND} L ${CX - w} ${SPRING} A ${r} ${r} 0 0 1 ${CX} ${apex(w).toFixed(1)} A ${r} ${r} 0 0 1 ${CX + w} ${SPRING} L ${CX + w} ${GROUND}`
}

const CORE_Y = GROUND - 34
const REQUEST = `M -8 ${GROUND} L ${CX - 40} ${GROUND} Q ${CX} ${GROUND} ${CX} ${CORE_Y}`
const ANSWER = `M ${CX} ${CORE_Y} Q ${CX} ${GROUND} ${CX + 40} ${GROUND} L 648 ${GROUND}`
const motion = (path: string, delay: number): CSSProperties => ({
  offsetPath: `path('${path}')`,
  animation: `stack-travel 6s ease-in-out ${delay}s infinite`,
})

export function GateArches() {
  const { t } = useTranslation()
  const [active, setActive] = useState(LAYERS.length - 1)
  const [held, setHeld] = useState(false)
  useEffect(() => {
    if (held || window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) return
    const id = window.setInterval(() => setActive((i) => (i + LAYERS.length - 1) % LAYERS.length), 1800)
    return () => window.clearInterval(id)
  }, [held])
  const current = LAYERS[active]
  const select = (i: number) => (setActive(i), setHeld(true))

  return (
    <figure className="relative mx-auto flex w-full max-w-[640px] flex-col gap-3">
      <svg viewBox="0 0 640 500" className="h-auto w-full overflow-visible" aria-hidden="true" focusable="false">
        <defs>
          <radialGradient id="kapi-isik" cx="50%" cy="50%" r="50%">
            <stop offset="0%" stopColor="var(--primary)" stopOpacity="0.55" />
            <stop offset="100%" stopColor="var(--primary)" stopOpacity="0" />
          </radialGradient>
        </defs>

        {/* Katman arası dolgu: seçili katmanın kemer bandı */}
        {LAYERS.map((l, i) => {
          if (i !== active) return null
          const inner = i === 0 ? null : LAYERS[i - 1].w
          return (
            <path
              key={l.n}
              d={inner === null ? `${arch(l.w)} Z` : `${arch(l.w)} L ${CX + inner} ${GROUND} ${reverse(inner)} Z`}
              className="fill-primary/10"
            />
          )
        })}

        {/* Kemerler */}
        {LAYERS.map((l, i) => (
          <g key={l.n} className="cursor-pointer" onMouseEnter={() => select(i)} onMouseLeave={() => setHeld(false)}>
            <path d={arch(l.w)} className="fill-none stroke-transparent" strokeWidth={22} />
            <path
              d={arch(l.w)}
              className={cn(
                "fill-none transition-[stroke,stroke-width] duration-300",
                i === active ? "stroke-primary" : "stroke-foreground/35"
              )}
              strokeWidth={i === active ? 2.5 : 1.25}
            />
            <Plaque y={apex(l.w) + 26} on={i === active} label={`0${l.n} · ${t(l.name)}`} />
          </g>
        ))}

        {/* Zemin ve çekirdek */}
        <line x1={0} y1={GROUND} x2={640} y2={GROUND} className="stroke-border" strokeWidth={1.5} />
        <ellipse cx={CX} cy={CORE_Y} rx={48} ry={30} fill="url(#kapi-isik)" className="stack-breathe" />
        <circle cx={CX} cy={CORE_Y} r={7} className="fill-primary" />
        <text
          x={CX}
          y={CORE_Y + 26}
          textAnchor="middle"
          className="fill-primary font-mono text-[10px] tracking-widest uppercase"
        >
          {t("Veri")}
        </text>

        {/* Soru girer, kaynaklı cevap çıkar */}
        {[0, 3].map((d) => (
          <circle key={`s${d}`} r={5} className="stack-moving fill-primary" style={motion(REQUEST, d)} />
        ))}
        {[0, 3].map((d) => (
          <g key={`c${d}`} className="stack-moving" style={motion(ANSWER, d + 2.8)}>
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
        <text x={8} y={GROUND - 12} className="fill-muted-foreground font-mono text-[11px] tracking-widest uppercase">
          {t("Soru")}
        </text>
        <text
          x={632}
          y={GROUND - 12}
          textAnchor="end"
          className="fill-muted-foreground font-mono text-[11px] tracking-widest uppercase"
        >
          {t("Kaynaklı cevap")}
        </text>
        <text
          x={CX}
          y={GROUND + 32}
          textAnchor="middle"
          className="fill-muted-foreground font-mono text-[11px] tracking-widest uppercase"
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
          "Hisar'ın kapısı: altı katman iç içe altı kemer (içten dışa silikon, Model Hub, Inference, RAGaaS, çerçeve ve agent'lar), en içte kurumun verisi. Soru kapıdan girip bütün katmanlardan geçerek veriye ulaşır, cevap kaynak numarasıyla döner; veri kapının dışına çıkmaz."
        )}
      </figcaption>
    </figure>
  )
}

/** Bir kemeri ters yönde (sağ ayaktan sol ayağa) çizen yol parçası: bant dolgusu için. */
function reverse(w: number) {
  const r = ROUND * w
  return `L ${CX + w} ${SPRING} A ${r} ${r} 0 0 0 ${CX} ${apex(w).toFixed(1)} A ${r} ${r} 0 0 0 ${CX - w} ${SPRING} L ${CX - w} ${GROUND}`
}

/** Kemer tepesindeki kitabe: çizgiler yazının altından geçmez. Genişlik yazı uzunluğundan (eş aralıklı yazı). */
function Plaque({ y, on, label }: { y: number; on: boolean; label: string }) {
  const w = label.length * 9 + 18
  return (
    <g>
      <rect
        x={CX - w / 2}
        y={y - 11}
        width={w}
        height={22}
        rx={11}
        className={cn(
          "transition-[fill,stroke] duration-300",
          on ? "fill-primary stroke-primary" : "fill-card stroke-border"
        )}
      />
      <text
        x={CX}
        y={y + 4}
        textAnchor="middle"
        className={cn(
          "font-mono text-[11.5px] tracking-[0.14em] uppercase transition-[fill] duration-300",
          on ? "fill-primary-foreground font-semibold" : "fill-muted-foreground"
        )}
      >
        {label}
      </text>
    </g>
  )
}
