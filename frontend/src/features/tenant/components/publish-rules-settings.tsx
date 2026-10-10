import { useId, useState } from "react"
import { ShieldCheckIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Switch } from "@/components/ui/switch"
import { errorMessage } from "@/lib/errors"
import { formatDateTime } from "@/lib/format"
import { usePublishRules, useSavePublishRules } from "../hooks/use-tenant"
import type { PublishRules } from "../types"

/**
 * Yayın kuralları (ADR-043): platform yayına kapı koymaz; kurum isterse koyar. Kural yokken her yönetici taslağı
 * istediği an yayınlar. Kurallar yalnızca yeni yayını durdurur; yayındaki sürüme dokunmaz.
 */
export function PublishRulesSettings() {
  const rules = usePublishRules()
  if (rules.isPending) return <LoadingSkeleton rows={2} />
  if (rules.isError) return <ErrorState error={rules.error} onRetry={() => void rules.refetch()} />
  return <PublishRulesForm key={rules.data.changed_at ?? "varsayilan"} data={rules.data} />
}

function PublishRulesForm({ data }: { data: PublishRules }) {
  const { t } = useTranslation()
  const save = useSavePublishRules()
  const [requireEval, setRequireEval] = useState(data.require_eval)
  const [scoreOn, setScoreOn] = useState(data.min_eval_score != null)
  const [score, setScore] = useState(String(data.min_eval_score ?? 80))
  const evalId = useId()
  const scoreSwitchId = useId()
  const scoreId = useId()
  const parsed = Number(score)
  const scoreValid = !scoreOn || (score.trim() !== "" && Number.isInteger(parsed) && parsed >= 0 && parsed <= 100)
  const next = { require_eval: requireEval, min_eval_score: scoreOn && scoreValid ? parsed : null }
  const dirty = next.require_eval !== data.require_eval || next.min_eval_score !== (data.min_eval_score ?? null)

  function reset() {
    setRequireEval(data.require_eval)
    setScoreOn(data.min_eval_score != null)
    setScore(String(data.min_eval_score ?? 80))
  }

  async function onSave() {
    try {
      await save.mutateAsync(next)
      toast.success(t("Yayın kuralları kaydedildi."))
    } catch {
      // hata aşağıda
    }
  }

  return (
    <section
      aria-labelledby="yayin-kurallari-baslik"
      className="flex flex-col gap-4 rounded-xl border bg-card p-5 shadow-xs"
    >
      <div className="flex items-start gap-4">
        <span className="flex size-11 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary">
          <ShieldCheckIcon aria-hidden className="size-5" />
        </span>
        <div className="flex min-w-0 flex-1 flex-col gap-0.5">
          <h2 id="yayin-kurallari-baslik" className="text-base font-semibold">
            {t("Yayın kuralları")}
          </h2>
          <p className="text-sm text-muted-foreground">
            {t(
              "İsteğe bağlı. Kural koymazsan yöneticiler taslağı istediği an yayınlar; koyarsan kuralı geçmeyen taslak yayınlanmaz."
            )}
          </p>
          {data.changed_at && (
            <p className="text-xs text-muted-foreground">
              {t("Son değişiklik: {{date}}", { date: formatDateTime(data.changed_at) })}
            </p>
          )}
        </div>
      </div>

      <div className="flex flex-col gap-3">
        <div className="flex items-start justify-between gap-4">
          <div className="flex min-w-0 flex-col gap-0.5">
            <Label htmlFor={evalId}>{t("Değerlendirme zorunlu")}</Label>
            <p className="text-xs text-muted-foreground">
              {t("Son değişiklikten sonra en az bir değerlendirme koşulmuş olmalı.")}
            </p>
          </div>
          <Switch id={evalId} checked={requireEval} onCheckedChange={setRequireEval} />
        </div>
        <div className="flex items-start justify-between gap-4">
          <div className="flex min-w-0 flex-col gap-0.5">
            <Label htmlFor={scoreSwitchId}>{t("Asgari değerlendirme skoru")}</Label>
            <p className="text-xs text-muted-foreground">
              {t("Bu taslakla koşan son değerlendirme eşiğin altındaysa yayın durur.")}
            </p>
          </div>
          <Switch id={scoreSwitchId} checked={scoreOn} onCheckedChange={setScoreOn} />
        </div>
        {scoreOn && (
          <div className="flex items-center gap-2 self-end">
            <Label htmlFor={scoreId} className="text-sm text-muted-foreground">
              {t("Eşik (%)")}
            </Label>
            <Input
              id={scoreId}
              type="number"
              inputMode="numeric"
              min={0}
              max={100}
              step={1}
              className="w-20"
              value={score}
              aria-invalid={!scoreValid}
              onChange={(e) => setScore(e.target.value)}
            />
          </div>
        )}
        {!scoreValid && (
          <p role="alert" className="text-right text-xs text-destructive">
            {t("Eşik 0–100 arası tam sayı olmalı.")}
          </p>
        )}
      </div>

      {(dirty || save.isError) && (
        <div className="flex flex-wrap items-center justify-end gap-3">
          {save.isError && (
            <p role="alert" className="min-w-0 flex-1 text-sm text-destructive">
              {errorMessage(save.error)}
            </p>
          )}
          <Button type="button" variant="ghost" disabled={save.isPending} onClick={reset}>
            {t("Vazgeç")}
          </Button>
          <Button type="button" disabled={save.isPending || !dirty || !scoreValid} onClick={() => void onSave()}>
            {save.isPending ? t("Kaydediliyor…") : t("Kaydet")}
          </Button>
        </div>
      )}
    </section>
  )
}
