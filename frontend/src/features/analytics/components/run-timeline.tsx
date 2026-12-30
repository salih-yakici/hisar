import { useState } from "react"
import { Link } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"
import { cn } from "cn"

import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { StepRows } from "@/components/shared/step-rows"
import { Button } from "@/components/ui/button"
import { runDetailStateValues } from "@/lib/api-types.gen"
import { enumMap } from "@/lib/enum-map"
import { formatNumber, formatSeconds } from "@/lib/format"
import { k } from "@/lib/i18n"
import { RUN_FILTERS, runSteps, type RunFilter } from "../run-steps"
import type { RunContent, RunDetail } from "../types"

const FILTERS: readonly RunFilter[] = ["all", "tools", "problems"]

/** İçerik isteğinin durumu (TanStack Query sonucu bu biçimi karşılar) */
interface ContentState {
  data?: RunContent
  isPending?: boolean
  error?: Error | null
  refetch?: () => unknown
}

/** İçerik neden yok (`written`: kayıt var, adımı yok); `null`: `Scope` kendisi yazar. Yazılıyorsa yoklanmaz. */
const MISSING = enumMap(runDetailStateValues)<string | null>({
  written: k("Bu koşuda gösterilecek ayrıntı yok."),
  pending: k("Komut kaydı yazılıyor."),
  failed: k("Bu koşunun komut kaydı yazılamadı."),
  off: null,
  expired: k("Saklama süresi doldu."),
  out_of_scope: k("Bu kanalda komut kaydı tutulmaz."),
})

/** Kartın alt yazısı: satırlarda ne göründüğü ve içerik yoksa nedeni. */
function Scope({ content, canOpenSettings }: { content?: RunContent; canOpenSettings: boolean }) {
  const { t } = useTranslation()
  if (content?.state === "written" && content.steps.length > 0)
    return t("Komutlar ve sonuçlar maskelenmiş ve kısaltılmıştır. Soru ve cevap burada yer almaz.")
  if (content?.state === "off") {
    const setting = t("Ayarlar › Koşu ayrıntısı kaydı")
    return (
      <>
        {t("Adımların adı ve sonucu görünür. Komut ve sonuçları da saklamak için:")}{" "}
        {canOpenSettings ? (
          <Link
            to="/settings"
            search={{ section: "org" }}
            hash="run-detail"
            className="text-primary underline underline-offset-4"
          >
            {setting}
          </Link>
        ) : (
          setting
        )}
        .
      </>
    )
  }
  const why = content && MISSING[content.state]
  return (
    <>
      {t("Adımların adı ve sonucu görünür. Soru ve cevap burada yer almaz.")}
      {why && ` ${t(why)}`}
    </>
  )
}

/**
 * Tek koşu (ADR-050, KAY): özet sayılar ve "Ne yaptı" — model turları, araç adımları (alt görevin iç adımlarıyla), onay,
 * araç sınırı, üretilen dosya, yeniden deneme, yedek model ve ön kontrol. Soru ve cevap yok (ANAYASA §7.7). Kurum kaydı
 * açtıysa komut ve sonuçlar `content` ile (Aşama 2; izin yoksa verilmez). Veri çekmez.
 */
export function RunTimeline({
  run,
  content,
  canOpenSettings = false,
}: {
  run: RunDetail
  content?: ContentState
  /** Kaydı açabilen kişi: kapalıyken cümle ayara bağlanır */
  canOpenSettings?: boolean
}) {
  const { t } = useTranslation()
  const [filter, setFilter] = useState<RunFilter>("all")
  const { steps, problems, files, dropped } = runSteps(run, content?.data)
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
              <Scope content={content?.data} canOpenSettings={canOpenSettings} />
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
        {content?.error && <ErrorState error={content.error} onRetry={content.refetch} />}
        {content?.isPending ? (
          <LoadingSkeleton rows={4} />
        ) : steps.length === 0 ? (
          <p className="text-sm text-muted-foreground">
            {t("Bu koşu için ayrıntı yok (koşu izi eklenmeden önce kaydedilmiş).")}
          </p>
        ) : shown.length === 0 ? (
          <p className="text-sm text-muted-foreground">{t("Gösterilecek adım yok.")}</p>
        ) : (
          // Süzgeç değişince satırlar yeniden kurulur: açılmış sonuç başka adımda açık kalmasın
          <StepRows key={filter} label={t("Adımlar")} steps={shown} />
        )}
        {dropped > 0 && (
          <p className="text-label text-muted-foreground">
            {t("Koşu çok uzun olduğu için bazı adımlar gösterilmedi ({{count}}).", { count: dropped })}
          </p>
        )}
        {content?.data?.truncated && (
          <p className="text-label text-muted-foreground">
            {t("Koşu çok uzun olduğu için bazı adımların ayrıntısı yazılmadı.")}
          </p>
        )}
      </section>
    </div>
  )
}
