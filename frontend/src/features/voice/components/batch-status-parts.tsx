import { useTranslation } from "react-i18next"

import { StatusBadge } from "@/components/shared/status-badge"
import { Progress } from "@/components/ui/progress"
import { batchStatusValues, pathsVoiceCallsGetParametersQuerySentimentAnyOf0Values } from "@/lib/api-types.gen"
import { enumMap } from "@/lib/enum-map"
import { k } from "@/lib/i18n"
import type { Batch, BatchStatus } from "@/features/voice/types"
import type { StatusTone } from "@/components/shared/status-badge"

const STATUS = enumMap(batchStatusValues)<[string, StatusTone]>({
  draft: [k("Taslak"), "neutral"],
  waiting_window: [k("Gece bekliyor"), "warning"],
  queued: [k("Sırada"), "warning"],
  running: [k("İşleniyor"), "warning"],
  done: [k("Bitti"), "success"],
  failed: [k("Durdu"), "danger"],
  canceled: [k("İptal edildi"), "neutral"],
})

export const SENTIMENT = enumMap(pathsVoiceCallsGetParametersQuerySentimentAnyOf0Values)<
  [string, "success" | "neutral" | "danger"]
>({
  olumlu: [k("Olumlu"), "success"],
  notr: [k("Nötr"), "neutral"],
  olumsuz: [k("Olumsuz"), "danger"],
  positive: [k("Olumlu"), "success"],
  neutral: [k("Nötr"), "neutral"],
  negative: [k("Olumsuz"), "danger"],
})

export function BatchStatusBadge({ status }: { status: BatchStatus }) {
  const { t } = useTranslation()
  const [label, tone] = STATUS[status]
  return <StatusBadge tone={tone}>{t(label)}</StatusBadge>
}

/** İlerleme: işlenen (biten + başarısız) / toplam kayıt. */
export function BatchProgress({ batch }: { batch: Batch }) {
  const { t } = useTranslation()
  const processed = batch.done + batch.failed
  const pct = batch.files ? Math.round((processed / batch.files) * 100) : 0
  return (
    <div className="flex flex-col gap-1">
      <Progress value={pct} aria-label={t("İlerleme")} className="[&>[data-slot=progress-indicator]]:bg-voice" />
      <p className="text-xs text-muted-foreground tabular-nums">
        {batch.failed
          ? t("{{processed}} / {{files}} kayıt işlendi, {{failed}} başarısız", {
              processed,
              files: batch.files,
              failed: batch.failed,
            })
          : t("{{processed}} / {{files}} kayıt işlendi", { processed, files: batch.files })}
      </p>
    </div>
  )
}
