import type { ReactNode } from "react"
import { PlayIcon, SquareIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { Button } from "@/components/ui/button"
import { Progress } from "@/components/ui/progress"
import { isActive } from "../api"
import { REPEATS, type Repeats, repeatsOf, toMinutes } from "../report"
import { useCancelEvalRun, useEvalEstimate, type useStartEvalRun } from "../hooks/use-evaluations"
import type { EvalDraft, EvalEnvironments, EvalRun, EvalTarget } from "../types"
import { InlineError } from "@/components/shared/inline-error"
import { oneOf } from "@/lib/lookup"

/** Koşu çubuğu: başlat (hedef, tekrar) ya da süren koşunun ilerlemesi ve durdurma. */
const EVAL_TARGETS = ["draft", "test", "production"] as const satisfies readonly EvalTarget[]

export function RunBar({
  assistantId,
  draft,
  caseCount,
  latest,
  arm,
  start,
  onStart,
  target,
  onTarget,
  repeats,
  onRepeats,
  environments,
  notes,
}: {
  assistantId: string
  draft: EvalDraft | null
  caseCount: number
  latest?: EvalRun
  /** Son koşu yan yanaysa taban kolu: ilerleme iki kolun toplamı, durdurma ikisini birden durdurur */
  arm?: EvalRun
  start: ReturnType<typeof useStartEvalRun>
  onStart: () => void
  target: EvalTarget
  onTarget: (t: EvalTarget) => void
  repeats: Repeats
  onRepeats: (n: Repeats) => void
  environments?: EvalEnvironments
  /** Başlatmadan önce bilinmesi gerekenler (DAK); koşu sürerken görünmez */
  notes?: ReactNode
}) {
  const { t } = useTranslation()
  const cancel = useCancelEvalRun(assistantId)
  const active = latest && isActive(latest)
  const done = (latest?.done ?? 0) + (arm?.done ?? 0)
  const total = (latest?.total ?? 0) + (arm?.total ?? 0)

  return (
    <div className="flex flex-col gap-3 rounded-lg border bg-secondary/40 p-4">
      {active ? (
        <>
          <div className="flex flex-wrap items-center justify-between gap-2 text-sm">
            <span className="font-medium">
              {latest.status === "queued"
                ? t("Sırada bekliyor…")
                : t("{{done}} / {{total}} cevap değerlendirildi", { done, total })}
            </span>
            <Button
              type="button"
              variant="outline"
              size="sm"
              disabled={cancel.isPending}
              onClick={() => cancel.mutate({ assistantId, runId: latest.id })}
            >
              <SquareIcon aria-hidden /> {t("Durdur")}
            </Button>
          </div>
          <Progress
            value={total ? Math.round((done / total) * 100) : 0}
            aria-label={arm ? t("Karşılaştırma ilerlemesi") : t("Değerlendirme ilerlemesi")}
          />
          {arm ? (
            <PairProgress assistantId={assistantId} repeats={latest.repeats} left={total ? 1 - done / total : 1} />
          ) : (
            <p className="text-xs text-muted-foreground">
              {t("Arka planda sürüyor; sayfadan ayrılabilirsin. Soru başına yaklaşık bir dakika.")}
            </p>
          )}
        </>
      ) : (
        <div className="flex flex-wrap items-center gap-3">
          <Button type="button" onClick={onStart} disabled={start.isPending || caseCount === 0}>
            <PlayIcon aria-hidden /> {start.isPending ? t("Başlatılıyor…") : t("Değerlendirmeyi başlat")}
          </Button>
          {environments && (environments.test != null || environments.production != null) && (
            <label className="flex items-center gap-2 text-xs text-muted-foreground">
              {t("Hedef")}
              <select
                className="h-8 rounded-md border bg-background px-2 text-sm text-foreground"
                value={target}
                onChange={(e) => {
                  const next = e.target.value
                  if (oneOf(EVAL_TARGETS, next)) onTarget(next)
                }}
              >
                <option value="draft">{t("Taslak")}</option>
                {environments.test != null && (
                  <option value="test">{t("Test (v{{v}})", { v: environments.test })}</option>
                )}
                {environments.production != null && (
                  <option value="production">{t("Üretim (v{{v}})", { v: environments.production })}</option>
                )}
              </select>
            </label>
          )}
          <label className="flex items-center gap-2 text-xs text-muted-foreground">
            {t("Tekrar")}
            <select
              className="h-8 rounded-md border bg-background px-2 text-sm text-foreground"
              value={repeats}
              onChange={(e) => {
                const next = repeatsOf(e.target.value)
                if (next) onRepeats(next)
              }}
              aria-describedby="retry-help"
            >
              {REPEATS.map((n) => (
                <option key={n} value={n}>
                  {n === 1 ? t("1 kez") : t("{{n}} kez", { n })}
                </option>
              ))}
            </select>
          </label>
          <span id="retry-help" className="sr-only">
            {t(
              "Aynı soru birkaç kez sorulur; bazen geçip bazen kalan (kararsız) sorular görünür. Token tekrar sayısıyla çarpılır."
            )}
          </span>
          <span className="text-xs text-muted-foreground">
            {caseCount === 0
              ? t("Önce soru setine soru ekle ve kaydet.")
              : target !== "draft"
                ? t("{{count}} soru · yayın sürümüyle", { count: caseCount })
                : draft
                  ? t("{{count}} soru · kaydedilmemiş ayarlarla", { count: caseCount })
                  : t("{{count}} soru · kayıtlı ayarlarla", { count: caseCount })}
          </span>
        </div>
      )}
      {!active && notes}
      {(start.isError || cancel.isError) && <InlineError error={start.error ?? cancel.error} />}
    </div>
  )
}

/** Yan yana koşunun kalan süresi: tahminin kalan payı; tahmin yoksa süre yazılmaz. */
function PairProgress({ assistantId, repeats, left }: { assistantId: string; repeats: number; left: number }) {
  const { t } = useTranslation()
  const duration = useEvalEstimate(assistantId, repeats).data?.duration_ms
  return (
    <p className="text-xs text-muted-foreground">
      {duration != null && `${t("Yaklaşık {{count}} dakika kaldı.", { count: toMinutes(duration * left) })} `}
      {t("Sayfadan ayrılabilirsin; arka planda sürer. Puanlar iki taraf da bitince görünür.")}
    </p>
  )
}
