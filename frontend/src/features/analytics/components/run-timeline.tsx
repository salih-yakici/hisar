import { useState } from "react"
import { useTranslation } from "react-i18next"
import { cn } from "cn"

import { StepRows } from "@/components/shared/step-rows"
import { Button } from "@/components/ui/button"
import { formatNumber, formatSeconds } from "@/lib/format"
import { RUN_FILTERS, runSteps, type RunFilter } from "../run-steps"
import type { RunDetail } from "../types"

const FILTERS: readonly RunFilter[] = ["all", "tools", "problems"]

/**
 * Tek koşu (ADR-050, KAY): özet sayılar ve "Ne yaptı" — model turları, araç adımları (alt görevin iç adımlarıyla), onay,
 * araç sınırı, üretilen dosya, yeniden deneme, yedek model ve ön kontrol. Soru, cevap, araç girdisi / çıktısı yok
 * (ANAYASA §7.7). Veri çekmez.
 */
export function RunTimeline({ run }: { run: RunDetail }) {
  const { t } = useTranslation()
  const [filter, setFilter] = useState<RunFilter>("all")
  const { steps, problems, files, dropped } = runSteps(run)
  const shown = steps.filter(RUN_FILTERS[filter].keep)
  const facts: [string, string][] = [
    [t("Süre"), t("{{n}} sn", { n: formatSeconds(run.duration_ms) })],
    [t("Araç çağrısı"), formatNumber(run.tool_calls.length)],
    [t("Sorun"), formatNumber(problems)],
    [t("Üretilen dosya"), formatNumber(files)],
    [t("Token (girdi / çıktı)"), `${formatNumber(run.prompt_tokens)} / ${formatNumber(run.completion_tokens)}`],
    [t("Model turu"), formatNumber(run.turns)],
    [t("Yeniden deneme"), formatNumber(run.retries)],
    [t("Yedek model"), run.fallback_used ? t("Denendi") : t("Hayır")],
  ]
  return (
    <div className="flex flex-col gap-5">
      <section className="flex flex-col gap-4 rounded-xl border bg-card p-5 shadow-xs">
        <dl className="grid grid-cols-2 gap-x-6 gap-y-3 sm:grid-cols-4">
          {facts.map(([label, value]) => (
            <div key={label} className="flex flex-col gap-0.5">
              <dt className="text-xs text-muted-foreground">{label}</dt>
              <dd className="font-semibold tabular-nums">{value}</dd>
            </div>
          ))}
        </dl>
        {(run.error_code || run.request_id) && (
          <p className="flex flex-wrap gap-x-4 gap-y-1 text-label text-muted-foreground">
            {run.error_code && (
              <span>
                {t("Hata kodu")}:{" "}
                <code className="font-mono" translate="no">
                  {run.error_code}
                </code>
              </span>
            )}
            {run.request_id && <span className="break-all">{t("Referans: {{id}}", { id: run.request_id })}</span>}
          </p>
        )}
      </section>

      <section aria-labelledby="run-steps" className="flex flex-col gap-3 rounded-xl border bg-card p-5 shadow-xs">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="flex flex-col gap-1">
            <h2 id="run-steps" className="text-base font-semibold">
              {t("Ne yaptı")}
            </h2>
            <p className="text-label text-muted-foreground">
              {t("Adımların adı ve sonucu görünür. Soru ve cevap burada yer almaz.")}
            </p>
          </div>
          {steps.length > 0 && (
            <div role="group" aria-label={t("Adım süzgeci")} className="flex gap-1 rounded-lg bg-muted p-0.5">
              {FILTERS.map((f) => (
                <Button
                  key={f}
                  type="button"
                  size="sm"
                  variant="ghost"
                  className={cn("min-h-11 sm:min-h-0", filter === f && "bg-card shadow-xs hover:bg-card")}
                  aria-pressed={filter === f}
                  onClick={() => setFilter(f)}
                >
                  {t(RUN_FILTERS[f].label)}
                </Button>
              ))}
            </div>
          )}
        </div>
        {steps.length === 0 ? (
          <p className="text-sm text-muted-foreground">
            {t("Bu koşu için ayrıntı yok (koşu izi eklenmeden önce kaydedilmiş).")}
          </p>
        ) : shown.length === 0 ? (
          <p className="text-sm text-muted-foreground">{t("Gösterilecek adım yok.")}</p>
        ) : (
          <StepRows label={t("Adımlar")} steps={shown} />
        )}
        {dropped > 0 && (
          <p className="text-label text-muted-foreground">
            {t("Koşu çok uzun olduğu için bazı adımlar gösterilmedi ({{count}}).", { count: dropped })}
          </p>
        )}
      </section>
    </div>
  )
}
