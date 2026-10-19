/** Görev ayrıntısı (OT O1): bilgi, düzenle / sil, koşu geçmişi (cevap metni; adımlar Analitik › Koşular'da). */
import { useState } from "react"
import { Link, useNavigate } from "@tanstack/react-router"
import { PencilIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"
import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { StatusBadge } from "@/components/shared/status-badge"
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
import { Dialog, DialogContent } from "@/components/ui/dialog"
import { errorMessage } from "@/lib/errors"
import { formatDateTime } from "@/lib/format"
import { k } from "@/lib/i18n"
import type { Task, TaskRun } from "../api"
import { useDeleteTask, useTask, useTaskAssistants, useTaskRuns } from "../hooks"
import { TaskForm } from "./task-form"
import { TaskActions, TaskStatus, useScheduleText } from "./task-parts"

const RUN: Record<string, { label: string; tone: "success" | "warning" | "danger" | "neutral" }> = {
  queued: { label: k("Sırada"), tone: "neutral" },
  running: { label: k("Çalışıyor"), tone: "warning" },
  completed: { label: k("Tamamlandı"), tone: "success" },
  failed: { label: k("Başarısız"), tone: "danger" },
  requires_action: { label: k("Onay bekliyor"), tone: "warning" },
}

export function TaskDetail({ taskId }: { taskId: string }) {
  const task = useTask(taskId)
  if (task.isPending) return <LoadingSkeleton rows={4} />
  if (task.isError) return <ErrorState error={task.error} onRetry={() => task.refetch()} />
  return <Loaded task={task.data} />
}

function Loaded({ task }: { task: Task }) {
  const { t } = useTranslation()
  const assistants = useTaskAssistants()
  const scheduleText = useScheduleText()
  const [editing, setEditing] = useState(false)
  const assistant = assistants.data?.find((a) => a.id === task.assistant_id)
  return (
    <div className="flex flex-col gap-6">
      <section className="flex flex-col gap-3 rounded-xl border bg-card p-5 shadow-xs">
        <div className="flex flex-wrap items-center gap-2">
          <h2 className="text-base font-semibold">{task.name}</h2>
          <TaskStatus task={task} />
        </div>
        <dl className="grid grid-cols-[auto_minmax(0,1fr)] gap-x-4 gap-y-1.5 text-sm">
          <dt className="text-muted-foreground">{t("Asistan")}</dt>
          <dd>{assistant?.name ?? t("Asistan bulunamadı")}</dd>
          <dt className="text-muted-foreground">{t("Zamanlama")}</dt>
          <dd>{scheduleText(task.cron)}</dd>
          <dt className="text-muted-foreground">{t("Talimat")}</dt>
          <dd className="break-words whitespace-pre-line">{task.instructions}</dd>
          {!task.enabled && task.paused_reason && (
            <>
              <dt className="text-muted-foreground">{t("Durma nedeni")}</dt>
              <dd className="text-warning">{task.paused_reason}</dd>
            </>
          )}
        </dl>
        <div className="flex flex-wrap items-center gap-2">
          <TaskActions task={task} />
          <Button size="sm" variant="ghost" onClick={() => setEditing(true)}>
            <PencilIcon aria-hidden /> {t("Düzenle")}
          </Button>
          <DeleteTask task={task} />
        </div>
      </section>
      <section aria-labelledby="gorev-gecmis" className="flex flex-col gap-3">
        <h2 id="gorev-gecmis" className="text-base font-semibold">
          {t("Geçmiş")}
        </h2>
        <History taskId={task.id} />
      </section>
      <Dialog open={editing} onOpenChange={setEditing}>
        <DialogContent className="max-h-[90svh] overflow-y-auto sm:max-w-xl">
          {editing && <TaskForm task={task} onDone={() => setEditing(false)} />}
        </DialogContent>
      </Dialog>
    </div>
  )
}

function History({ taskId }: { taskId: string }) {
  const { t } = useTranslation()
  const runs = useTaskRuns(taskId)
  if (runs.isPending) return <LoadingSkeleton rows={3} />
  if (runs.isError) return <ErrorState error={runs.error} onRetry={() => runs.refetch()} />
  if (runs.data.length === 0)
    return <EmptyState description={t("Görev henüz çalışmadı. “Şimdi çalıştır” ile hemen deneyebilirsin.")} />
  return (
    <ul className="flex flex-col divide-y rounded-xl border bg-card shadow-xs" aria-label={t("Görev geçmişi")}>
      {runs.data.map((r) => (
        <RunRow key={r.id} run={r} />
      ))}
    </ul>
  )
}

function RunRow({ run }: { run: TaskRun }) {
  const { t } = useTranslation()
  const s = RUN[run.status] ?? { label: run.status, tone: "neutral" as const }
  return (
    <li className="flex flex-col gap-2 p-4">
      <span className="flex flex-wrap items-center gap-2 text-sm">
        <StatusBadge tone={s.tone}>{t(s.label)}</StatusBadge>
        <span className="text-muted-foreground">{formatDateTime(run.created_at)}</span>
        {run.duration_ms != null && (
          <span className="text-muted-foreground">{t("{{s}} sn", { s: Math.round(run.duration_ms / 1000) })}</span>
        )}
        {run.steps > 0 && <span className="text-muted-foreground">{t("{{count}} adım", { count: run.steps })}</span>}
        <Link
          to="/analitik/kosular/$runId"
          params={{ runId: run.id }}
          className="ml-auto text-xs underline-offset-4 hover:underline"
        >
          {t("Koşu ayrıntısı")}
        </Link>
      </span>
      {run.answer ? (
        <details className="text-sm">
          <summary className="cursor-pointer text-muted-foreground select-none hover:text-foreground">
            {t("Cevabı göster")}
          </summary>
          <p className="mt-2 break-words whitespace-pre-line">{run.answer}</p>
        </details>
      ) : (
        run.error_code && (
          <span className="text-xs text-muted-foreground">{t("Hata: {{code}}", { code: run.error_code })}</span>
        )
      )}
    </li>
  )
}

function DeleteTask({ task }: { task: Task }) {
  const { t } = useTranslation()
  const [open, setOpen] = useState(false)
  const remove = useDeleteTask()
  const navigate = useNavigate()
  const confirm = async () => {
    try {
      await remove.mutateAsync(task.id)
    } catch {
      return
    }
    toast.success(t("“{{name}}” görevi silindi.", { name: task.name }))
    void navigate({ to: "/gorevler" })
  }
  return (
    <AlertDialog open={open} onOpenChange={(next) => !remove.isPending && setOpen(next)}>
      <AlertDialogTrigger asChild>
        <Button size="sm" variant="ghost" className="text-destructive hover:text-destructive">
          {t("Sil")}
        </Button>
      </AlertDialogTrigger>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle className="break-words">
            {t("“{{name}}” silinsin mi?", { name: task.name })}
          </AlertDialogTitle>
          <AlertDialogDescription>
            {t("Zamanlama kaldırılır; geçmiş koşuların kaydı Analitik › Koşular'da kalır.")}
          </AlertDialogDescription>
        </AlertDialogHeader>
        {remove.isError && (
          <p role="alert" className="text-sm text-destructive">
            {errorMessage(remove.error)}
          </p>
        )}
        <AlertDialogFooter>
          <AlertDialogCancel disabled={remove.isPending}>{t("Vazgeç")}</AlertDialogCancel>
          <Button variant="destructive" onClick={() => void confirm()} disabled={remove.isPending}>
            {remove.isPending ? t("Siliniyor…") : t("Görevi sil")}
          </Button>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  )
}
