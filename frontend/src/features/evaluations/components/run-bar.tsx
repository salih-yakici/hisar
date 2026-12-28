import type { ReactNode } from "react"
import { PlayIcon, SquareIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { Button } from "@/components/ui/button"
import { Progress } from "@/components/ui/progress"
import { isActive } from "../api"
import { useCancelEvalRun, type useStartEvalRun } from "../hooks/use-evaluations"
import type { EvalDraft, EvalRun, EvalTarget } from "../types"
import { InlineError } from "@/components/shared/inline-error"
import { oneOf } from "@/lib/lookup"

/** Koşu çubuğu: başlat (hedef, tekrar) ya da süren koşunun ilerlemesi ve durdurma. */
const EVAL_TARGETS = ["draft", "test", "production"] as const satisfies readonly EvalTarget[]

export function RunBar({
  assistantId,
  draft,
  caseCount,
  latest,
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
  start: ReturnType<typeof useStartEvalRun>
  onStart: () => void
  target: EvalTarget
  onTarget: (t: EvalTarget) => void
  repeats: number
  onRepeats: (n: number) => void
  environments?: { test: number | null; production: number | null }
  /** Başlatmadan önce bilinmesi gerekenler (DAK); koşu sürerken görünmez */
  notes?: ReactNode
}) {
  const { t } = useTranslation()
  const cancel = useCancelEvalRun(assistantId)
  const active = latest && isActive(latest)

  return (
    <div className="flex flex-col gap-3 rounded-lg border bg-secondary/40 p-4">
      {active ? (
        <>
          <div className="flex flex-wrap items-center justify-between gap-2 text-sm">
            <span className="font-medium">
              {latest.status === "queued"
                ? t("Sırada bekliyor…")
                : t("{{done}} / {{total}} cevap değerlendirildi", { done: latest.done, total: latest.total })}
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
            value={latest.total ? Math.round((latest.done / latest.total) * 100) : 0}
            aria-label={t("Değerlendirme ilerlemesi")}
          />
          <p className="text-xs text-muted-foreground">
            {t("Arka planda sürüyor; sayfadan ayrılabilirsin. Soru başına yaklaşık bir dakika.")}
          </p>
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
              onChange={(e) => onRepeats(Number(e.target.value))}
              aria-describedby="retry-help"
            >
              {[1, 2, 3, 5].map((n) => (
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
