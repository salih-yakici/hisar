import { useEffect, useState } from "react"
import { cn } from "cn"
import { useTranslation } from "react-i18next"

import { k } from "@/lib/i18n"

/** Karşılama hero'su — Hisar burcu: iş planının altı katmanı önden, düz çizilmiş bir kulenin eşit genişlikte altı
 * bandı (her katman eşit değerde). Temelde silikon, tepede kuleyi taçlandıran agent'lar ve mazgallar. Bantlar sırayla
 * yanar; alttaki düğmeler (ya da bandın üstüne gelmek) katmanı seçer ve açıklamasını gösterir. Azaltılmış harekette
 * durağan. SVG dekoratif; anlamı figcaption ve düğmeler taşır. */
const X = 150
const WIDTH = 190
const BAND = 50
const GAP = 6
const TOP = 70

/** Yukarıdan aşağı: taç (agent'lar) → temel (silikon). */
const LAYERS = [
  { n: "6", name: k("Agent'lar"), detail: k("harness · şablon · MCP") },
  { n: "5", name: k("Çerçeve"), detail: k("kimlik · kota · KVKK") },
  { n: "4", name: "RAGaaS", detail: k("doküman · kaynaklı cevap") },
  { n: "3", name: k("Inference"), detail: k("OpenAI uyumlu API") },
  { n: "2", name: k("Model Hub"), detail: k("Qwen · embedding") },
  { n: "1", name: k("Silikon"), detail: k("H200 · GPU havuzu") },
] as const
const DESCRIPTIONS: Record<string, string> = {
  "1": k("Bulutpark veri merkezinde H200 GPU'lar; bütün modeller burada çalışır."),
  "2": k("Hazır modeller: Qwen ana model, embedding, reranker ve guardrail."),
  "3": k("OpenAI uyumlu tek API; serverless, token başına. Kodun değişmeden çalışır."),
  "4": k("Kurumun dokümanlarıyla arama; her cevap kaynak numarasıyla."),
  "5": k("Kimlik, kota, maliyet, denetim kaydı ve KVKK maskeleme bütün servisleri sarar."),
  "6": k("Kendi agent'ını tasarla: şablonlar, MCP ile sistem bağlantısı, onaylı yazma, otonom görevler."),
}

const yOf = (i: number) => TOP + i * (BAND + GAP)
const BASE = yOf(LAYERS.length - 1) + BAND
/** Taçtaki mazgallar: beş diş. */
const MERLONS = Array.from({ length: 5 }, (_, i) => X + 8 + i * ((WIDTH - 16 - 22) / 4))

export function Tower() {
  const { t } = useTranslation()
  const [active, setActive] = useState(0)
  const [held, setHeld] = useState(false)
  useEffect(() => {
    if (held || window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) return
    const id = window.setInterval(() => setActive((i) => (i + 1) % LAYERS.length), 2000)
    return () => window.clearInterval(id)
  }, [held])
  const current = LAYERS[active]
  const select = (i: number) => (setActive(i), setHeld(true))

  return (
    <figure className="relative mx-auto flex w-full max-w-[600px] flex-col gap-3">
      <svg viewBox="0 0 600 470" className="h-auto w-full" aria-hidden="true" focusable="false">
        {/* Taç: mazgallar */}
        {MERLONS.map((x) => (
          <rect
            key={x}
            x={x}
            y={TOP - 26}
            width={22}
            height={20}
            rx={3}
            className={cn("transition-[fill] duration-300", active === 0 ? "fill-primary" : "fill-foreground/80")}
          />
        ))}

        {/* Bantlar */}
        {LAYERS.map((l, i) => {
          const y = yOf(i)
          const on = i === active
          return (
            <g key={l.n} className="cursor-pointer" onMouseEnter={() => select(i)} onMouseLeave={() => setHeld(false)}>
              <rect
                x={X}
                y={y}
                width={WIDTH}
                height={BAND}
                rx={6}
                className={cn(
                  "transition-[fill,stroke] duration-300",
                  on ? "fill-primary stroke-primary" : "fill-card stroke-foreground/25"
                )}
                strokeWidth={1.5}
              />
              <text
                x={X + WIDTH / 2}
                y={y + BAND / 2 + 5}
                textAnchor="middle"
                className={cn(
                  "font-sans text-[14px] font-semibold tracking-[0.12em] uppercase transition-[fill] duration-300",
                  on ? "fill-primary-foreground" : "fill-foreground"
                )}
              >
                {t(l.name)}
              </text>
              <line
                x1={X + WIDTH + 12}
                y1={y + BAND / 2}
                x2={X + WIDTH + 44}
                y2={y + BAND / 2}
                className={cn("transition-[stroke] duration-300", on ? "stroke-primary" : "stroke-border")}
                strokeWidth={1.5}
              />
              <text
                x={X + WIDTH + 54}
                y={y + BAND / 2 - 3}
                className={cn(
                  "font-mono text-[12px] tracking-widest transition-[fill] duration-300",
                  on ? "fill-primary font-semibold" : "fill-muted-foreground"
                )}
              >
                {`0${l.n}`}
              </text>
              <text x={X + WIDTH + 54} y={y + BAND / 2 + 14} className="fill-muted-foreground font-sans text-[12.5px]">
                {t(l.detail)}
              </text>
            </g>
          )
        })}

        {/* Zemin */}
        <line
          x1={X - 90}
          y1={BASE + 14}
          x2={X + WIDTH + 90}
          y2={BASE + 14}
          className="stroke-border"
          strokeWidth={1.5}
        />
        <text
          x={X + WIDTH / 2}
          y={BASE + 40}
          textAnchor="middle"
          className="fill-muted-foreground font-mono text-[11px] tracking-widest uppercase"
        >
          {t("Bulutpark veri merkezi · Türkiye")}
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
          "Hisar burcu: platformun altı katmanı eşit genişlikte üst üste; temelde silikon, sonra Model Hub, Inference, RAGaaS, çerçeve ve kuleyi taçlandıran agent'lar. Hepsi Türkiye'deki Bulutpark veri merkezinde."
        )}
      </figcaption>
    </figure>
  )
}
