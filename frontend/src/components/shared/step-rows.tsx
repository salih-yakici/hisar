/**
 * Asistanın adım satırları (KAY): Analitik'te koşu ekranı ve sohbetteki cevabın adımları ortak. Bütün metin düz metindir
 * (HTML, markdown ve bağlantı çizilmez); görünmeyen karakter işaretle gösterilir (`visibleText`). Veri çekmez.
 */
import { useTranslation } from "react-i18next"
import { cn } from "cn"

import { formatSeconds } from "@/lib/format"
import { visibleText } from "@/lib/visible-text"

export interface StepView {
  title: string
  /** Sonuç ve sayı: "Python · başarılı", "8 kayıt" */
  detail?: string
  /** Ne yaptı: aranan metin, komut, gönderilen bilgi; `code` eş aralıklı */
  what?: { text: string; code?: boolean }
  /** Tıklayınca açılan sonuç */
  result?: { label: string; text: string }
  ms?: number | null
  tone?: "danger" | "warning"
  /** Alt görevin / alt asistanın iç adımları */
  steps?: StepView[]
}

const TONES = { none: "text-muted-foreground", danger: "text-destructive", warning: "text-warning" } as const

export function StepRows({ steps, label }: { steps: StepView[]; label?: string }) {
  return (
    <ol aria-label={label} className="flex flex-col divide-y">
      {steps.map((s, i) => (
        <StepRow key={i} step={s} />
      ))}
    </ol>
  )
}

function StepRow({ step: s }: { step: StepView }) {
  const { t } = useTranslation()
  const tone = TONES[s.tone ?? "none"]
  return (
    <li className="flex flex-col gap-1.5 py-2.5 text-label">
      <div className="flex items-start justify-between gap-3">
        <div className="flex min-w-0 flex-col gap-0.5">
          <span className="text-sm font-medium break-words">{visibleText(s.title)}</span>
          {s.detail && <span className={cn("break-words", tone)}>{visibleText(s.detail)}</span>}
          {s.what && (
            <span
              translate="no"
              className={cn(
                "max-h-48 overflow-auto break-words whitespace-pre-wrap",
                s.what.code && "font-mono text-xs"
              )}
            >
              {visibleText(s.what.text)}
            </span>
          )}
        </div>
        {s.ms != null && (
          <span className={cn("shrink-0 tabular-nums", tone)}>{t("{{n}} sn", { n: formatSeconds(s.ms) })}</span>
        )}
      </div>
      {s.result && (
        <details>
          <summary className="w-fit cursor-pointer rounded-sm py-3 font-medium text-primary select-none hover:underline focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none sm:py-0.5">
            {s.result.label}
          </summary>
          <pre
            translate="no"
            className="mt-1 max-h-80 overflow-auto rounded-md border bg-muted/40 p-3 font-mono text-xs break-words whitespace-pre-wrap"
          >
            {visibleText(s.result.text)}
          </pre>
        </details>
      )}
      {s.steps && s.steps.length > 0 && (
        <div className="border-l pl-3">
          <StepRows steps={s.steps} />
        </div>
      )}
    </li>
  )
}
