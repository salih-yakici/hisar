import { useState } from "react"
import { ArrowDownIcon, ArrowUpIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { cn } from "cn"

import { StepItems } from "@/components/shared/chat/steps"
import { StatusBadge } from "@/components/shared/status-badge"
import { Switch } from "@/components/ui/switch"
import { k } from "@/lib/i18n"
import { problemLabel } from "@/lib/problems"
import { usedWebSearch, type Change } from "../report"
import type { EvalResult } from "../types"
import { formatSeconds } from "@/lib/format"
import { lookup } from "@/lib/lookup"

const VERDICT = {
  correct: { label: k("Doğru"), tone: "success" },
  partial: { label: k("Kısmen"), tone: "warning" },
  incorrect: { label: k("Yanlış"), tone: "danger" },
  error: { label: k("Hata"), tone: "neutral" },
} as const

/** Soru başına sonuç: karar, önceki koşuya göre değişim; açılınca beklenen ↔ verilen, gerekçe, kontroller. */
export function RunResults({ results, changes }: { results: EvalResult[]; changes: Map<number, Change> }) {
  const { t } = useTranslation()
  const [onlyFailing, setOnlyFailing] = useState(false)
  const shown = onlyFailing ? results.filter((r) => !r.passed) : results
  // DG: tekrarlı koşuda soru başına geçen / toplam deneme (kararsız: bazen geçip bazen kalan)
  const rates = new Map<number, { passed: number; total: number }>()
  for (const r of results) {
    const cur = rates.get(r.position) ?? { passed: 0, total: 0 }
    rates.set(r.position, { passed: cur.passed + (r.passed ? 1 : 0), total: cur.total + 1 })
  }
  const webCount = new Set(results.filter(usedWebSearch).map((r) => r.position)).size
  return (
    <div className="flex flex-col gap-3">
      {webCount > 0 && (
        <p className="rounded-md border border-warning/30 bg-warning/10 px-3 py-2 text-label">
          {t(
            "Web araması açık: {{count}} soruda cevap internet sonucuna dayanıyor. İnternet sonuçları zamanla değiştiği için bu sorular tekrar koşuda farklı sonuç verebilir.",
            { count: webCount }
          )}
        </p>
      )}
      <label className="flex items-center gap-2 self-end text-sm text-muted-foreground">
        <Switch checked={onlyFailing} onCheckedChange={setOnlyFailing} />
        {t("Yalnızca geçmeyenler")}
      </label>
      {shown.length === 0 ? (
        <p className="text-sm text-muted-foreground">{t("Geçmeyen soru yok.")}</p>
      ) : (
        <ol className="flex flex-col divide-y rounded-lg border bg-card" aria-label={t("Sonuçlar")}>
          {shown.map((r) => (
            <ResultRow
              key={`${r.position}-${r.attempt ?? 0}`}
              result={r}
              change={(r.attempt ?? 0) === 0 ? changes.get(r.position) : undefined}
              rate={rates.get(r.position)}
            />
          ))}
        </ol>
      )}
    </div>
  )
}

function ResultRow({
  result: r,
  change,
  rate,
}: {
  result: EvalResult
  change?: Change
  rate?: { passed: number; total: number }
}) {
  const { t } = useTranslation()
  const verdict = lookup(VERDICT, r.verdict) ?? VERDICT.error
  const checks = [
    { ok: r.must_include_ok, label: k("Olmazsa olmaz ifadeler") },
    { ok: r.source_ok, label: k("Beklenen kaynağa atıf") },
    { ok: r.refuse_ok, label: k("Bulunamadı dedi") },
    { ok: r.tools_ok, label: k("Beklenen araçlar") },
    { ok: r.behavior_ok, label: k("Beklenen davranış") },
    { ok: r.budget_ok, label: k("Adım / token sınırı") },
  ].flatMap(({ ok, label }) => (ok == null ? [] : [{ ok, label }]))
  const steps = r.steps ?? []
  return (
    <li>
      <details className="group">
        <summary className="flex cursor-pointer list-none items-center gap-3 px-4 py-3 outline-none focus-visible:ring-3 focus-visible:ring-ring/50 [&::-webkit-details-marker]:hidden">
          <span className="w-6 shrink-0 text-right text-xs text-muted-foreground tabular-nums">{r.position + 1}</span>
          <StatusBadge tone={r.passed ? "success" : verdict.tone}>
            {r.passed ? t("Geçti") : t(verdict.label)}
          </StatusBadge>
          <span className="min-w-0 flex-1 truncate text-sm">{r.question}</span>
          {usedWebSearch(r) && (
            <span className="shrink-0">
              <StatusBadge tone="warning">{t("Web araması")}</StatusBadge>
            </span>
          )}
          {rate && rate.total > 1 && (
            <span className="flex shrink-0 items-center gap-1.5 text-xs text-muted-foreground tabular-nums">
              {t("deneme {{n}}", { n: (r.attempt ?? 0) + 1 })}
              {(r.attempt ?? 0) === 0 && (
                <StatusBadge tone={rate.passed === rate.total ? "success" : rate.passed === 0 ? "danger" : "warning"}>
                  {rate.passed > 0 && rate.passed < rate.total
                    ? t("kararsız {{passed}}/{{total}}", rate)
                    : `${rate.passed}/${rate.total}`}
                </StatusBadge>
              )}
            </span>
          )}
          {change === "improved" && (
            <span className="flex items-center gap-0.5 text-xs text-success">
              <ArrowUpIcon aria-hidden className="size-3.5" />
              {t("düzeldi")}
            </span>
          )}
          {change === "regressed" && (
            <span className="flex items-center gap-0.5 text-xs text-destructive">
              <ArrowDownIcon aria-hidden className="size-3.5" />
              {t("bozuldu")}
            </span>
          )}
        </summary>
        <div className="flex flex-col gap-3 px-4 pb-4 pl-13 text-sm">
          <div className="grid gap-3 md:grid-cols-2">
            <div className="flex flex-col gap-1">
              <span className="text-xs text-muted-foreground">{t("Beklenen")}</span>
              <p className="break-words whitespace-pre-line">
                {r.refuse ? t("Cevap dokümanlarda yok; asistan uydurmamalı.") : r.expected || "—"}
              </p>
            </div>
            <div className="flex flex-col gap-1">
              <span className="text-xs text-muted-foreground">{t("Asistanın cevabı")}</span>
              <p className="break-words whitespace-pre-line">{r.answer || "—"}</p>
              {r.sources.length > 0 && (
                <p className="text-xs text-muted-foreground">
                  {r.sources
                    .map((s) => `[${s.n}] ${[s.filename, s.heading_path.join(" › ")].filter(Boolean).join(" · ")}`)
                    .join("  ")}
                </p>
              )}
            </div>
          </div>
          {r.reason && (
            <p className="rounded-md bg-secondary/60 px-3 py-2 text-label">
              <span className="font-medium">{t("Yargıç")}: </span>
              {r.reason}
            </p>
          )}
          {checks.length > 0 && (
            <ul className="flex flex-wrap gap-1.5" aria-label={t("Kesin kontroller")}>
              {checks.map((c) => (
                <li key={c.label}>
                  <StatusBadge tone={c.ok ? "success" : "danger"}>
                    <span className={cn(!c.ok && "line-through")}>{t(c.label)}</span>
                  </StatusBadge>
                </li>
              ))}
            </ul>
          )}
          {(r.problems ?? []).length > 0 && (
            <p className="text-label text-muted-foreground">
              {t("Ajan katmanının yakaladığı sorunlar: {{list}}", {
                list: (r.problems ?? []).map((p) => problemLabel(p)).join(", "),
              })}
            </p>
          )}
          {steps.length > 0 && (
            <div className="flex flex-col gap-1 text-label text-muted-foreground">
              <span className="text-xs">{t("Adımlar ({{count}})", { count: r.step_count ?? steps.length })}</span>
              <StepItems steps={steps} />
            </div>
          )}
          {(r.duration_ms != null || r.tokens != null) && (
            <span className="text-xs text-muted-foreground tabular-nums">
              {[
                r.duration_ms != null && t("{{n}} sn", { n: formatSeconds(r.duration_ms) }),
                r.tokens != null && t("{{n}} token", { n: r.tokens }),
              ]
                .filter(Boolean)
                .join(" · ")}
            </span>
          )}
        </div>
      </details>
    </li>
  )
}
