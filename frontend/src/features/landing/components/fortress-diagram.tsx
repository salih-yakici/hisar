import type { CSSProperties } from "react"
import { useTranslation } from "react-i18next"

import { k } from "@/lib/i18n"

/** "Hisar surları" (docs/10 › Landing): mimari, iç içe surlar olarak. İstek soldaki kapıdan girer, her
 * suru (geçit ve koruma → asistanlar → arama → modeller) geçip çekirdekteki veriye ulaşır; cevap kaynak
 * numarasıyla sağdaki kapıdan çıkar. Veri çekirdekten hiç çıkmaz. Dekoratif çizim + metin açıklaması. */
const CX = 300
const CY = 215
const GAP = (11 * Math.PI) / 180 // kapı açıklığı (yarım açı)

/** Ürün kavramları (teknoloji adları değil): geçit, ajan katmanı, vektör dizini, S3 nesne deposu. */
const WALLS = [
  { r: 196, label: k("Model geçidi · KVKK koruması"), detail: k("anahtar · kota · maskeleme") },
  { r: 152, label: k("Ajan katmanı · MCP"), detail: k("asistanlar · araçlar · bağlı sistemler") },
  { r: 110, label: k("Arama (RAG)"), detail: k("anlamsal + kelime · vektör dizini") },
  { r: 70, label: k("Modeller"), detail: k("kendi GPU'larımızda") },
] as const
const CORE_R = 36
// Nokta soldaki dış kapıdan (x = CX - 196 - 40) çekirdeğe; cevap çekirdekten sağ dış kapının ötesine
const START = CX - 236
const END = CX + 236

function wallPath(r: number) {
  const dx = r * Math.cos(GAP)
  const dy = r * Math.sin(GAP)
  return (
    `M ${CX + dx} ${CY - dy} A ${r} ${r} 0 0 0 ${CX - dx} ${CY - dy} ` +
    `M ${CX - dx} ${CY + dy} A ${r} ${r} 0 0 0 ${CX + dx} ${CY + dy}`
  )
}

/** Duvarın yanma anı: noktanın o duvarı geçtiği an (giriş %6–44, çıkış %56–94 doğrusal yaklaşık). */
function delays(r: number) {
  const inAt = 0.06 + ((CX - r - START) / (CX - START)) * 0.38
  const outAt = 0.56 + ((r - CORE_R) / (END - CX)) * 0.38
  return [inAt, outAt].map((t) => `${(t * 6 - 6).toFixed(2)}s`)
}

export function FortressDiagram() {
  const { t } = useTranslation()
  return (
    <figure className="relative mx-auto w-full max-w-[600px]">
      <svg viewBox="0 0 600 430" className="h-auto w-full" aria-hidden="true" focusable="false">
        <defs>
          <radialGradient id="kale-cekirdek" cx="50%" cy="50%" r="50%">
            <stop offset="0%" stopColor="var(--primary)" stopOpacity="0.9" />
            <stop offset="100%" stopColor="var(--primary)" stopOpacity="0" />
          </radialGradient>
        </defs>

        {/* Zemin halkaları (ince) + yanan sur çizgisi */}
        {WALLS.map((w) => {
          const [inDelay, outDelay] = delays(w.r)
          return (
            <g key={w.r}>
              <circle
                cx={CX}
                cy={CY}
                r={w.r}
                className="fill-none stroke-border"
                strokeWidth={22}
                strokeOpacity={0.25}
              />
              <path
                d={wallPath(w.r)}
                className="fill-none stroke-muted-foreground"
                strokeWidth={2}
                strokeOpacity={0.5}
              />
              <path
                d={wallPath(w.r)}
                className="fortress-wall fill-none stroke-primary"
                strokeWidth={2.5}
                style={{ animationDelay: inDelay } as CSSProperties}
              />
              <path
                d={wallPath(w.r)}
                className="fortress-wall fill-none stroke-primary"
                strokeWidth={2.5}
                style={{ animationDelay: outDelay } as CSSProperties}
              />
              <text
                x={CX}
                y={CY - w.r + 26}
                textAnchor="middle"
                className="fill-foreground font-sans text-[12.5px] font-semibold"
              >
                {t(w.label)}
              </text>
              <text
                x={CX}
                y={CY + w.r - 16}
                textAnchor="middle"
                className="fill-muted-foreground font-sans text-[10.5px]"
              >
                {t(w.detail)}
              </text>
            </g>
          )
        })}

        {/* Çekirdek: veri */}
        <circle cx={CX} cy={CY} r={CORE_R + 30} fill="url(#kale-cekirdek)" className="fortress-core" />
        <circle cx={CX} cy={CY} r={CORE_R} className="fill-primary" />
        <text x={CX} y={CY - 2} textAnchor="middle" className="fill-primary-foreground font-sans text-[13px] font-bold">
          {t("Verin")}
        </text>
        <text x={CX} y={CY + 13} textAnchor="middle" className="fill-primary-foreground font-mono text-[8px]">
          {t("veritabanı · S3")}
        </text>

        {/* Kapı ekseni */}
        <line
          x1={START}
          y1={CY}
          x2={CX - CORE_R}
          y2={CY}
          className="stroke-primary"
          strokeWidth={1}
          strokeDasharray="3 5"
          strokeOpacity={0.5}
        />
        <line
          x1={CX + CORE_R}
          y1={CY}
          x2={END}
          y2={CY}
          className="stroke-primary"
          strokeWidth={1}
          strokeDasharray="3 5"
          strokeOpacity={0.5}
        />

        {/* İstek ve cevap */}
        <circle
          cx={START}
          cy={CY}
          r={6}
          className="fortress-request fill-primary"
          style={{ "--fortress-in": `${CX - CORE_R - START}px` } as CSSProperties}
        />
        <g className="fortress-answer" style={{ "--fortress-out": `${END - CX - CORE_R}px` } as CSSProperties}>
          <rect
            x={CX + CORE_R - 12}
            y={CY - 9}
            width={24}
            height={18}
            rx={5}
            className="fill-card stroke-primary"
            strokeWidth={1.5}
          />
          <text
            x={CX + CORE_R}
            y={CY + 4}
            textAnchor="middle"
            className="fill-primary font-mono text-[10px] font-semibold"
          >
            [1]
          </text>
        </g>

        {/* Kenar etiketleri */}
        <text x={14} y={CY - 18} className="fill-foreground font-sans text-[12.5px] font-semibold">
          {t("Soru")}
        </text>
        <text x={14} y={CY + 26} className="fill-muted-foreground font-sans text-[11px]">
          {t("uygulaman · portal")}
        </text>
        <text x={586} y={CY - 18} textAnchor="end" className="fill-foreground font-sans text-[12.5px] font-semibold">
          {t("Kaynaklı cevap")}
        </text>
        <text x={586} y={CY + 26} textAnchor="end" className="fill-muted-foreground font-sans text-[11px]">
          {t("doküman · bölüm · sayfa")}
        </text>
      </svg>
      <figcaption className="sr-only">
        {t(
          "Hisar'ın mimarisi iç içe surlar olarak: dışta model geçidi ve KVKK koruması, içinde ajan katmanı ve MCP bağlantıları, arama, en içte modeller ve çekirdekte kurumun verisi. Soru dış kapıdan girip her suru geçerek veriye ulaşır; cevap kaynak numarasıyla döner, veri veri merkezinden çıkmaz."
        )}
      </figcaption>
    </figure>
  )
}
