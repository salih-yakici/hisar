/**
 * Görevin sağlığı: üst üste hatada önceden uyarı ("bir hata daha olursa durur") ve kendiliğinden durduğunda neden +
 * "Sorunu çözdüm, yeniden dene" (açar, hata serisini sıfırlar, hemen çalıştırır). Sınır hataları (hız, bütçe, bağlam)
 * asistanın değil ayarın sorunu: kimin neyi değiştireceği söylenir.
 */
import { AlertTriangleIcon, RotateCcwIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { Button } from "@/components/ui/button"
import { errorMessage, messageForCode } from "@/lib/errors"
import { k, translate } from "@/lib/i18n"
import type { Task } from "@/features/tasks/api"
import { useResumeTask, useRunTask } from "@/features/tasks/hooks"
import { useOpenNewRun } from "@/features/tasks/components/task-parts"
import { InlineError } from "@/components/shared/inline-error"

const LIMIT_HINTS: Record<string, string> = {
  quota_exceeded: k(
    "Görev dakikalık token sınırına ya da kurumun hız sınırına takıldı. Operatör, kurumun Kısıtlar bölümünden görevin dakikada token sınırını yükseltebilir."
  ),
  budget_exceeded: k("Görevin ya da kurumun harcama bütçesi doldu. Operatör ya da kurum sahibi bütçeyi artırabilir."),
  user_budget_exceeded: k(
    "Görevin sahibinin bu ayki token bütçesi doldu. Kurum sahibi Analitik › Kullanıcılar'dan bütçeyi artırabilir."
  ),
  context_too_long: k(
    "Görevin talimatı ve asistanın araçları modelin sınırını aşıyor. Talimatı kısalt ya da asistandaki bağlı sistem sayısını azalt."
  ),
}

/** Son hatanın açıklaması: sınır hatasında kimin neyi değiştireceği, değilse hata kodunun Türkçe metni. */
export function runErrorText(code: string): string {
  return LIMIT_HINTS[code] ? translate(LIMIT_HINTS[code]) : messageForCode(code)
}

export function FailureNotice({ task }: { task: Task }) {
  const { t } = useTranslation()
  const streak = task.failure_streak ?? 0
  if (!task.enabled || streak === 0) return null
  const left = Math.max(1, (task.failures_to_pause ?? 3) - streak)
  return (
    <p className="flex items-start gap-1.5 text-xs text-warning">
      <AlertTriangleIcon aria-hidden className="mt-px size-3.5 shrink-0" />
      <span className="break-words">
        {t("Üst üste {{count}} hata; {{left}} hata daha olursa görev durur.", { count: streak, left })}{" "}
        {task.last_error_code && runErrorText(task.last_error_code)}
      </span>
    </p>
  )
}

export function PausedNotice({ task }: { task: Task }) {
  const { t } = useTranslation()
  const resume = useResumeTask()
  const run = useRunTask()
  const openNewRun = useOpenNewRun()
  if (!task.auto_paused) return null
  const retry = async () => {
    try {
      await resume.mutateAsync(task.id) // açılış hata serisini sıfırlar
      await run.mutateAsync(task.id)
    } catch (e) {
      toast.error(errorMessage(e))
      return
    }
    await openNewRun({ ...task, enabled: true })
  }
  return (
    <InlineError
      as="div"
      className="flex flex-col gap-2 rounded-xl border border-warning/40 bg-warning/5 p-4 text-sm text-foreground"
    >
      <span className="flex items-center gap-2 font-medium">
        <AlertTriangleIcon aria-hidden className="size-4 text-warning" />
        {t("Görev kendiliğinden durdu: {{reason}}", { reason: task.paused_reason })}
      </span>
      {task.last_error_code && (
        <p className="text-muted-foreground">{t("Son hata: {{text}}", { text: runErrorText(task.last_error_code) })}</p>
      )}
      <Button
        size="sm"
        className="self-start"
        disabled={resume.isPending || run.isPending}
        onClick={() => void retry()}
      >
        <RotateCcwIcon aria-hidden /> {t("Sorunu çözdüm, yeniden dene")}
      </Button>
    </InlineError>
  )
}
