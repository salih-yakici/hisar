/** Görev ekranlarının ortak parçaları: zamanlamanın okunur hâli, durum rozeti, satır eylemleri (OT O1). */
import { PauseIcon, PlayIcon, ZapIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"
import { StatusBadge } from "@/components/shared/status-badge"
import { Button } from "@/components/ui/button"
import { errorMessage } from "@/lib/errors"
import { k } from "@/lib/i18n"
import type { Task } from "../api"
import { usePauseTask, useResumeTask, useRunTask } from "../hooks"
import { fromCron } from "../schedule"

/** Kademe (OT O2): 0 salt okunur · 1 öneri (yazma kuru) · 2 sahibinin onayıyla. */
export const LEVELS = {
  0: k("Yalnızca okur"),
  1: k("Önerir, yazmaz"),
  2: k("Sahibinin onayıyla yazar"),
  3: k("Kurallara uyanları kendisi yapar"),
  4: k("Bütün yazmaları kendisi yapar"),
} as const

export function useScheduleText() {
  const { t } = useTranslation()
  const day: Record<string, string> = {
    "1": t("Pazartesi"),
    "2": t("Salı"),
    "3": t("Çarşamba"),
    "4": t("Perşembe"),
    "5": t("Cuma"),
    "6": t("Cumartesi"),
    "7": t("Pazar"),
  }
  return (cron: string) => {
    const s = fromCron(cron)
    switch (s.preset) {
      case "daily":
        return t("Her gün {{time}}", { time: s.time })
      case "weekdays":
        return t("Hafta içi {{time}}", { time: s.time })
      case "weekly":
        return t("Her {{day}} {{time}}", { day: day[s.weekday], time: s.time })
      case "hourly":
        return s.everyHours <= 1 ? t("Her saat başı") : t("{{count}} saatte bir", { count: s.everyHours })
      default:
        return t("Özel: {{cron}}", { cron })
    }
  }
}

export function TaskStatus({ task }: { task: Task }) {
  const { t } = useTranslation()
  return task.enabled ? (
    <StatusBadge tone="success">{t("Etkin")}</StatusBadge>
  ) : (
    <StatusBadge tone="warning">{t("Durdu")}</StatusBadge>
  )
}

export function TaskActions({ task }: { task: Task }) {
  const { t } = useTranslation()
  const run = useRunTask()
  const pause = usePauseTask()
  const resume = useResumeTask()
  const act = async (fn: () => Promise<unknown>, done: string) => {
    try {
      await fn()
    } catch (e) {
      toast.error(errorMessage(e))
      return
    }
    toast.success(done)
  }
  return (
    <div className="flex flex-wrap items-center gap-2">
      <Button
        size="sm"
        variant="outline"
        disabled={!task.enabled || run.isPending}
        onClick={() => void act(() => run.mutateAsync(task.id), t("Görev kuyruğa alındı; sonuç geçmişte görünecek."))}
        aria-label={t("{{name}} görevini şimdi çalıştır", { name: task.name })}
      >
        <ZapIcon aria-hidden /> {t("Şimdi çalıştır")}
      </Button>
      {task.enabled ? (
        <Button
          size="sm"
          variant="ghost"
          disabled={pause.isPending}
          onClick={() => void act(() => pause.mutateAsync(task.id), t("Görev durduruldu."))}
          aria-label={t("{{name}} görevini durdur", { name: task.name })}
        >
          <PauseIcon aria-hidden /> {t("Durdur")}
        </Button>
      ) : (
        <Button
          size="sm"
          variant="ghost"
          disabled={resume.isPending}
          onClick={() => void act(() => resume.mutateAsync(task.id), t("Görev yeniden başlatıldı."))}
          aria-label={t("{{name}} görevini başlat", { name: task.name })}
        >
          <PlayIcon aria-hidden /> {t("Başlat")}
        </Button>
      )}
    </div>
  )
}
