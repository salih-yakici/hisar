/** Görev ekranlarının ortak parçaları: zamanlamanın okunur hâli, durum rozetleri, satır eylemleri (OT O1). */
import { Link, useNavigate } from "@tanstack/react-router"
import { HistoryIcon, PauseIcon, PlayIcon, ZapIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"
import { StatusBadge } from "@/components/shared/status-badge"
import { Button } from "@/components/ui/button"
import { errorMessage } from "@/lib/errors"
import { k } from "@/lib/i18n"
import type { Task } from "../api"
import { usePauseTask, useResumeTask, useRunTask } from "../hooks"
import { fromCron } from "../schedule"
import type { StatusTone } from "@/components/shared/status-badge"
import { agentRunStatusValues, type components } from "@/lib/api-types.gen"
import { enumMap } from "@/lib/enum-map"

/** Kademe (OT O2): 0 salt okunur · 1 öneri (yazma kuru) · 2 sahibinin onayıyla. */
export const LEVELS = {
  0: k("Yalnızca okur"),
  1: k("Önerir, yazmaz"),
  2: k("Sahibinin onayıyla yazar"),
  3: k("Kurallara uyanları kendisi yapar"),
  4: k("Bütün yazmaları kendisi yapar"),
} as const

/** Koşu durumu (geçmiş ve listedeki son koşu aynı rozetle). */
type AgentRunStatus = components["schemas"]["AgentRunStatus"]

export const RUN_STATUS = enumMap(agentRunStatusValues)<{ label: string; tone: StatusTone }>({
  queued: { label: k("Sırada"), tone: "neutral" },
  running: { label: k("Çalışıyor"), tone: "warning" },
  completed: { label: k("Tamamlandı"), tone: "success" },
  failed: { label: k("Başarısız"), tone: "danger" },
  requires_action: { label: k("Onay bekliyor"), tone: "warning" },
  cancelled: { label: k("Durduruldu"), tone: "neutral" },
})

export function RunStatus({ status }: { status: AgentRunStatus }) {
  const { t } = useTranslation()
  const s = RUN_STATUS[status]
  return <StatusBadge tone={s.tone}>{t(s.label)}</StatusBadge>
}

/** Çalıştırınca görevin geçmişine geçilir; yeni koşu belirince açılır (`after`: tetikten önceki son koşu). */
export function useOpenNewRun() {
  const navigate = useNavigate()
  return (task: Task) =>
    navigate({ to: "/tasks/$taskId", params: { taskId: task.id }, search: { after: task.last_run_id ?? "none" } })
}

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

/** `history`: listede "Görev geçmişi" butonu (ayrıntı sayfasında geçmiş zaten altta). */
export function TaskActions({ task, history = false }: { task: Task; history?: boolean }) {
  const { t } = useTranslation()
  const run = useRunTask()
  const pause = usePauseTask()
  const resume = useResumeTask()
  const openNewRun = useOpenNewRun()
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
        onClick={() =>
          void act(async () => {
            await run.mutateAsync(task.id)
            await openNewRun(task)
          }, t("Görev başlatıldı; adımları burada canlı izleyebilirsin."))
        }
        aria-label={t("{{name}} görevini şimdi çalıştır", { name: task.name })}
      >
        <ZapIcon aria-hidden /> {t("Şimdi çalıştır")}
      </Button>
      {history && (
        <Button size="sm" variant="outline" asChild>
          <Link
            to="/tasks/$taskId"
            params={{ taskId: task.id }}
            hash="task-history"
            aria-label={t("{{name}} görev geçmişi", { name: task.name })}
          >
            <HistoryIcon aria-hidden /> {t("Görev geçmişi")}
          </Link>
        </Button>
      )}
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
