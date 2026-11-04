/** Görev ayrıntısı (OT O1–O2): bilgi, düzenle (yalnızca sahibi) / sil, olay tetiği, koşu geçmişi (sonuç Playground
 * görünümüyle; kademe 1 önerileri — "Uygula" ile onaylı çalıştırılır; teşhis Analitik › Koşular'da). */
import { useEffect, useRef, useState } from "react"
import { Link, useLocation, useNavigate } from "@tanstack/react-router"
import { CheckCheckIcon, PencilIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"
import { SidePanel } from "@/components/shared/side-panel"
import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { StatusBadge } from "@/components/shared/status-badge"
import { Skeleton } from "@/components/ui/skeleton"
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
import { errorMessage, messageForCode } from "@/lib/errors"
import { formatDateTime } from "@/lib/format"
import type { Task, TaskRun } from "../api"
import { TaskRunView } from "./task-run-view"
import { useApplyTask, useDeleteTask, useRefreshTask, useTask, useTaskAssistants, useTaskRuns } from "../hooks"
import { TaskForm } from "./task-form"
import { FailureNotice, PausedNotice } from "./task-health"
import { LEVELS, RunStatus, TaskActions, TaskStatus, useOpenNewRun, useScheduleText } from "./task-parts"
import { TaskAutonomySection } from "./task-autonomy"
import { TaskMemorySection } from "./task-memory"
import { TaskTriggerSection } from "./task-trigger"

const WAIT_MS = 60_000

interface RunFocus {
  /** Açık koşu (adreste) */
  run?: string
  /** "Şimdi çalıştır"dan önceki son koşu ("none": hiç yoktu); yeni koşu gelene dek beklenir */
  after?: string
}

export function TaskDetail({ taskId, manager, ...focus }: { taskId: string; manager: boolean } & RunFocus) {
  const task = useTask(taskId)
  if (task.isPending) return <LoadingSkeleton rows={4} />
  if (task.isError) return <ErrorState error={task.error} onRetry={() => task.refetch()} />
  return <Loaded task={task.data} manager={manager} focus={focus} />
}

function Loaded({ task, manager, focus }: { task: Task; manager: boolean; focus: RunFocus }) {
  const { t } = useTranslation()
  const assistants = useTaskAssistants()
  const scheduleText = useScheduleText()
  const [editing, setEditing] = useState(false)
  // Listedeki "Görev geçmişi" (#task-history): içerik yüklendikten sonra geçmişe kaydırılır
  const hash = useLocation({ select: (l) => l.hash })
  const history = useRef<HTMLElement>(null)
  useEffect(() => {
    if (hash === "task-history") history.current?.scrollIntoView?.({ block: "start" })
  }, [hash])
  const assistant = assistants.data?.find((a) => a.id === task.assistant_id)
  return (
    <div className="flex flex-col gap-6">
      <PausedNotice task={task} />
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
          <dt className="text-muted-foreground">{t("Yazma")}</dt>
          <dd>{t(LEVELS[task.level ?? 0])}</dd>
          <dt className="text-muted-foreground">{t("Talimat")}</dt>
          <dd className="break-words whitespace-pre-line">{task.instructions}</dd>
          {!task.enabled && task.paused_reason && (
            <>
              <dt className="text-muted-foreground">{t("Durma nedeni")}</dt>
              <dd className="text-warning">{task.paused_reason}</dd>
            </>
          )}
        </dl>
        <FailureNotice task={task} />
        <div className="flex flex-wrap items-center gap-2">
          <TaskActions task={task} />
          {task.mine && (
            <Button size="sm" variant="ghost" onClick={() => setEditing(true)}>
              <PencilIcon aria-hidden /> {t("Düzenle")}
            </Button>
          )}
          <DeleteTask task={task} />
        </div>
      </section>
      {(task.mine || manager) && <TaskTriggerSection task={task} canSecretUrl={manager} />}
      {(task.mine || manager) && task.level >= 2 && <TaskAutonomySection task={task} />}
      <TaskMemorySection taskId={task.id} />
      <section ref={history} aria-labelledby="task-history" className="flex scroll-mt-20 flex-col gap-3">
        <h2 id="task-history" className="text-base font-semibold">
          {t("Geçmiş")}
        </h2>
        <History task={task} focus={focus} />
      </section>
      <SidePanel open={editing} onOpenChange={setEditing}>
        {editing && <TaskForm task={task} onDone={() => setEditing(false)} />}
      </SidePanel>
    </div>
  )
}

function History({ task, focus }: { task: Task; focus: RunFocus }) {
  const { t } = useTranslation()
  const navigate = useNavigate({ from: "/tasks/$taskId" })
  const refreshTask = useRefreshTask(task.id)
  // Bekleme süresi dolan tetik (önceki son koşuyla): her yeni "Şimdi çalıştır" yeniden bekler
  const [lateFor, setLateFor] = useState<string>()
  const late = focus.after !== undefined && lateFor === focus.after
  const waiting = focus.after !== undefined && !late
  const runs = useTaskRuns(task.id, waiting)
  useEffect(() => {
    // Tetik görevi durdurabilir (üst üste hata, günlük sınır): koşu gelmezse bekleme biter, neden görünür
    const after = focus.after
    if (after === undefined) return
    const timer = setTimeout(() => {
      setLateFor(after)
      refreshTask() // durduysa nedeni yukarıda görünür
    }, WAIT_MS)
    return () => clearTimeout(timer)
  }, [focus.after, refreshTask])
  const newest = runs.data?.[0]
  const arrived = waiting && newest !== undefined && newest.id !== focus.after
  useEffect(() => {
    // Yeni koşu geldi: adres onu gösterir (yenileyince de açık), bekleme biter
    if (arrived) void navigate({ search: { run: newest.id }, replace: true })
  }, [arrived, newest, navigate])
  const setOpen = (id: string, open: boolean) =>
    void navigate({ search: open ? { run: id } : {}, replace: true, resetScroll: false })
  if (runs.isPending) return <LoadingSkeleton rows={3} />
  if (runs.isError) return <ErrorState error={runs.error} onRetry={() => runs.refetch()} />
  if (runs.data.length === 0 && !waiting)
    return <EmptyState description={t("Görev henüz çalışmadı. “Şimdi çalıştır” ile hemen deneyebilirsin.")} />
  return (
    <ul className="flex flex-col divide-y rounded-xl border bg-card shadow-xs" aria-label={t("Görev geçmişi")}>
      {waiting && !arrived && (
        <li className="flex flex-col gap-2 p-4" aria-busy="true">
          <span role="status" className="flex items-center gap-2 text-sm">
            <RunStatus status="queued" />
            <span className="text-muted-foreground">
              {t("Görev başlıyor; koşu birkaç saniye içinde burada açılır.")}
            </span>
          </span>
          <Skeleton className="h-16 w-full" />
        </li>
      )}
      {late && (newest === undefined || newest.id === focus.after) && (
        <li role="status" className="p-4 text-sm text-muted-foreground">
          {task.enabled
            ? t("Koşu henüz başlamadı. Birazdan sayfayı yenileyerek yeniden bak.")
            : t("Koşu başlamadı: görev durduruldu. Durma nedeni yukarıda.")}
        </li>
      )}
      {runs.data.map((r) => (
        <RunRow key={r.id} run={r} task={task} focused={r.id === focus.run} onToggle={(open) => setOpen(r.id, open)} />
      ))}
    </ul>
  )
}

function RunRow({
  run,
  task,
  focused,
  onToggle,
}: {
  run: TaskRun
  task: Task
  focused: boolean
  onToggle: (open: boolean) => void
}) {
  const { t } = useTranslation()
  const active = run.status === "queued" || run.status === "running" || run.status === "requires_action"
  // Adresteki koşu (bildirim, listedeki "Sonucu gör", yeni çalıştırma) açık ve görünür; gerisi elle açılır
  const [toggled, setToggled] = useState<boolean>()
  const open = focused || (toggled ?? (active && task.mine))
  const row = useRef<HTMLLIElement>(null)
  useEffect(() => {
    if (focused) row.current?.scrollIntoView?.({ block: "start", behavior: "smooth" })
  }, [focused])
  const apply = useApplyTask()
  const openNewRun = useOpenNewRun()
  const doApply = async () => {
    try {
      await apply.mutateAsync(task.id)
    } catch (e) {
      toast.error(errorMessage(e))
      return
    }
    toast.success(t("Görev onaylı çalıştırılıyor; her yazma işlemi onay kutuna düşecek."))
    await openNewRun(task)
  }
  const toggle = () => {
    setToggled(!open)
    onToggle(!open)
  }
  return (
    <li ref={row} className="flex scroll-mt-20 flex-col gap-2 p-4">
      <span className="flex flex-wrap items-center gap-2 text-sm">
        <RunStatus status={run.status} />
        <span className="text-muted-foreground">{formatDateTime(run.created_at)}</span>
        {run.duration_ms != null && (
          <span className="text-muted-foreground">{t("{{s}} sn", { s: Math.round(run.duration_ms / 1000) })}</span>
        )}
        {run.steps > 0 && <span className="text-muted-foreground">{t("{{count}} adım", { count: run.steps })}</span>}
        <span className="ml-auto flex items-center gap-3">
          {task.mine && (
            <Button
              type="button"
              variant="link"
              size="sm"
              className="h-auto px-0 text-xs"
              onClick={toggle}
              aria-expanded={open}
            >
              {open ? t("Sonucu gizle") : t("Sonucu göster")}
            </Button>
          )}
          <Link
            to="/analytics/runs/$runId"
            params={{ runId: run.id }}
            className="text-xs underline-offset-4 hover:underline"
          >
            {t("Koşu ayrıntısı")}
          </Link>
        </span>
      </span>
      {open && <TaskRunView taskId={task.id} runId={run.id} />}
      {run.auto.length > 0 && (
        <div className="flex flex-col gap-1 text-sm">
          <span className="flex items-center gap-2">
            <StatusBadge tone="success">{t("Kendisi yaptı")}</StatusBadge>
            <span className="text-muted-foreground">{t("{{count}} yazma işlemi", { count: run.auto.length })}</span>
          </span>
          <ul className="flex flex-col gap-0.5 text-[13px] text-muted-foreground">
            {run.auto.map((step, i) => (
              <li key={i} className="font-mono break-all" translate="no">
                {step}
              </li>
            ))}
          </ul>
        </div>
      )}
      {run.proposed.length > 0 && (
        <div className="flex flex-col gap-2 rounded-lg border border-dashed p-3 text-sm">
          <span className="font-medium">
            {t("{{count}} önerilen yazma işlemi (yapılmadı)", { count: run.proposed.length })}
          </span>
          <ul className="flex flex-col gap-1 text-[13px] text-muted-foreground">
            {run.proposed.map((p, i) => (
              <li key={i} className="font-mono break-all" translate="no">
                {String(p.tool)}
              </li>
            ))}
          </ul>
          {task.mine && task.enabled && (
            <Button
              size="sm"
              variant="outline"
              className="self-start"
              disabled={apply.isPending}
              onClick={() => void doApply()}
            >
              <CheckCheckIcon aria-hidden /> {t("Uygula")}
            </Button>
          )}
        </div>
      )}
      {run.answer && !task.mine ? (
        <details className="text-sm">
          <summary className="cursor-pointer text-muted-foreground select-none hover:text-foreground">
            {t("Cevabı göster")}
          </summary>
          <p className="mt-2 break-words whitespace-pre-line">{run.answer}</p>
        </details>
      ) : (
        run.error_code &&
        !open && <span className="text-xs text-muted-foreground">{messageForCode(run.error_code)}</span>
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
    void navigate({ to: "/tasks" })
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
