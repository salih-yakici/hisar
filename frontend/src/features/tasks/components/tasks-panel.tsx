/** Otonom görevler listesi (OT O1–O2): görev ekle, şimdi çalıştır, durdur / başlat; tümünü durdur yöneticinin. */
import { useState } from "react"
import { Link } from "@tanstack/react-router"
import { PlusIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"
import { SidePanel } from "@/components/shared/side-panel"
import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import {
  AlertDialog,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from "@/components/ui/alert-dialog"
import { Button } from "@/components/ui/button"
import { errorMessage } from "@/lib/errors"
import { formatDateTime } from "@/lib/format"
import { useStopAllTasks, useTaskAssistants, useTasks } from "../hooks"
import { TaskForm } from "./task-form"
import { FailureNotice } from "./task-health"
import { LEVELS, RunStatus, TaskActions, TaskStatus, useScheduleText } from "./task-parts"

export function TasksPanel({ manager }: { manager: boolean }) {
  const { t } = useTranslation()
  const tasks = useTasks()
  const assistants = useTaskAssistants()
  const scheduleText = useScheduleText()
  const [adding, setAdding] = useState(false)
  const names = new Map((assistants.data ?? []).map((a) => [a.id, a.name]))
  const addButton = (
    <Button onClick={() => setAdding(true)}>
      <PlusIcon aria-hidden /> {t("Görev ekle")}
    </Button>
  )
  let body
  if (tasks.isPending) body = <LoadingSkeleton rows={3} />
  else if (tasks.isError) body = <ErrorState error={tasks.error} onRetry={() => tasks.refetch()} />
  else if (tasks.data.length === 0)
    body = (
      <EmptyState
        art="gorevler"
        description={t(
          "Henüz görev yok. Bir asistana zamanlanmış bir iş ver: örneğin her sabah açık kartların özeti, her pazartesi haftalık rapor."
        )}
        action={addButton}
      />
    )
  else
    body = (
      <ul className="flex flex-col divide-y rounded-xl border bg-card shadow-xs" aria-label={t("Görevler")}>
        {tasks.data.map((task) => (
          <li key={task.id} className="flex flex-wrap items-center gap-x-4 gap-y-2 p-4">
            <div className="flex min-w-0 flex-1 basis-60 flex-col gap-1">
              <span className="flex flex-wrap items-center gap-2">
                <Link
                  to="/tasks/$taskId"
                  params={{ taskId: task.id }}
                  className="font-medium underline-offset-4 hover:underline"
                >
                  {task.name}
                </Link>
                <TaskStatus task={task} />
              </span>
              <span className="text-xs text-muted-foreground">
                {[
                  names.get(task.assistant_id) ?? t("Asistan bulunamadı"),
                  scheduleText(task.cron),
                  t(LEVELS[task.level ?? 0]),
                  ...(task.mine ? [] : [t("Başka bir kullanıcının")]),
                ].join(" · ")}
              </span>
              <span className="flex flex-wrap items-center gap-x-2 gap-y-1 text-xs break-words text-muted-foreground">
                {!task.enabled && task.paused_reason
                  ? t("Durma nedeni: {{reason}}", { reason: task.paused_reason })
                  : task.last_run_at
                    ? t("Son çalışma: {{date}}", { date: formatDateTime(task.last_run_at) })
                    : t("Henüz çalışmadı")}
                {task.last_run_status && <RunStatus status={task.last_run_status} />}
                {task.last_run_id && task.mine && (
                  <Link
                    to="/tasks/$taskId"
                    params={{ taskId: task.id }}
                    search={{ run: task.last_run_id }}
                    className="text-primary underline-offset-4 hover:underline"
                  >
                    {t("Sonucu gör")}
                  </Link>
                )}
              </span>
              <FailureNotice task={task} />
            </div>
            <TaskActions task={task} history />
          </li>
        ))}
      </ul>
    )
  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        {manager && tasks.data?.some((x) => x.enabled) ? <StopAll /> : <span />}
        {(tasks.data?.length ?? 0) > 0 && addButton}
      </div>
      {body}
      <SidePanel open={adding} onOpenChange={setAdding}>
        {adding && <TaskForm onDone={() => setAdding(false)} />}
      </SidePanel>
    </div>
  )
}

/** Kurum düzeyinde durdurma: bütün görevler anında durur. */
function StopAll() {
  const { t } = useTranslation()
  const [open, setOpen] = useState(false)
  const stop = useStopAllTasks()
  const confirm = async () => {
    let done
    try {
      done = await stop.mutateAsync()
    } catch {
      return
    }
    toast.success(t("{{count}} görev durduruldu.", { count: done.count }))
    setOpen(false)
  }
  return (
    <AlertDialog open={open} onOpenChange={(next) => !stop.isPending && setOpen(next)}>
      <AlertDialogTrigger asChild>
        <Button variant="ghost" className="text-destructive hover:text-destructive">
          {t("Tümünü durdur")}
        </Button>
      </AlertDialogTrigger>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle>{t("Bütün görevler durdurulsun mu?")}</AlertDialogTitle>
          <AlertDialogDescription>
            {t(
              "Zamanlanmış hiçbir görev çalışmaz; her birini sonra ayrı ayrı başlatabilirsin. Süren koşu kendi sınırlarıyla biter."
            )}
          </AlertDialogDescription>
        </AlertDialogHeader>
        {stop.isError && (
          <p role="alert" className="text-sm text-destructive">
            {errorMessage(stop.error)}
          </p>
        )}
        <AlertDialogFooter>
          <AlertDialogCancel disabled={stop.isPending}>{t("Vazgeç")}</AlertDialogCancel>
          <Button variant="destructive" onClick={() => void confirm()} disabled={stop.isPending}>
            {stop.isPending ? t("Durduruluyor…") : t("Hepsini durdur")}
          </Button>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  )
}
