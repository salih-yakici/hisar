import { createFileRoute, Link } from "@tanstack/react-router"
import { ArrowLeftIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { useMe } from "@/features/auth/hooks/use-me"
import { TaskDetail } from "@/features/tasks/components/task-detail"
import { useDocumentTitle } from "@/hooks/use-document-title"
import { can } from "@/lib/permissions"

export const Route = createFileRoute("/_app/tasks_/$taskId")({
  component: TaskPage,
  // run: açık koşu (yenileyince de açık) · after: "Şimdi çalıştır"dan önceki son koşu; yeni koşu gelene dek beklenir
  validateSearch: (s: Record<string, unknown>): { run?: string; after?: string } => ({
    ...(typeof s.run === "string" ? { run: s.run } : {}),
    ...(typeof s.after === "string" ? { after: s.after } : {}),
  }),
})

/** Görev ayrıntısı ve geçmişi (OT O1); e-posta bildirimindeki bağlantı buraya gelir. */
function TaskPage() {
  const { t } = useTranslation()
  const { taskId } = Route.useParams()
  const { run, after } = Route.useSearch()
  const me = useMe()
  useDocumentTitle(t("Görev"))
  return (
    <div className="flex flex-col gap-4">
      <Link to="/tasks" className="flex w-fit items-center gap-1 text-sm text-muted-foreground hover:text-foreground">
        <ArrowLeftIcon aria-hidden className="size-4" /> {t("Görevler")}
      </Link>
      <TaskDetail taskId={taskId} manager={can(me, "harness.tasks.manage_all")} run={run} after={after} />
    </div>
  )
}
