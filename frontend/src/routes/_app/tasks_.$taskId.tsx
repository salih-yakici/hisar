import { createFileRoute, Link } from "@tanstack/react-router"
import { ArrowLeftIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { useMe } from "@/features/auth/hooks/use-me"
import { TaskDetail } from "@/features/tasks/components/task-detail"
import { useDocumentTitle } from "@/hooks/use-document-title"

export const Route = createFileRoute("/_app/tasks_/$taskId")({
  component: TaskPage,
  validateSearch: (s: Record<string, unknown>): { run?: string } => (typeof s.run === "string" ? { run: s.run } : {}),
})

/** Görev ayrıntısı ve geçmişi (OT O1); e-posta bildirimindeki bağlantı buraya gelir. */
function TaskPage() {
  const { t } = useTranslation()
  const { taskId } = Route.useParams()
  const { run } = Route.useSearch()
  const me = useMe()
  useDocumentTitle(t("Görev"))
  return (
    <div className="flex flex-col gap-4">
      <Link to="/tasks" className="flex w-fit items-center gap-1 text-sm text-muted-foreground hover:text-foreground">
        <ArrowLeftIcon aria-hidden className="size-4" /> {t("Görevler")}
      </Link>
      <TaskDetail taskId={taskId} manager={me.role === "owner" || me.role === "admin"} run={run} />
    </div>
  )
}
