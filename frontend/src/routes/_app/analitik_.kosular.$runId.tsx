import { Link, createFileRoute } from "@tanstack/react-router"
import { ArrowLeftIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { PageHeader } from "@/components/shared/page-header"
import { Button } from "@/components/ui/button"
import { useMe } from "@/features/auth/hooks/use-me"
import { RunTimeline } from "@/features/analytics/components/run-timeline"
import { useRun } from "@/features/analytics/hooks/use-runs"
import { useDocumentTitle } from "@/hooks/use-document-title"
import { ApiError } from "@/lib/api-error"

export const Route = createFileRoute("/_app/analitik_/kosular/$runId")({ component: RunPage })

function RunPage() {
  const { t } = useTranslation()
  useDocumentTitle(t("Koşu"))
  const { runId } = Route.useParams()
  const me = useMe()
  const canManage = me.role === "owner" || me.role === "admin"
  const run = useRun(runId)
  const back = (
    <Button asChild variant="ghost" size="sm">
      <Link to="/analitik/kosular">
        <ArrowLeftIcon aria-hidden /> {t("Koşular")}
      </Link>
    </Button>
  )
  if (!canManage) {
    return (
      <>
        <PageHeader title={t("Koşu")} />
        <EmptyState description={t("Koşu ayrıntısını kurum yöneticileri görür.")} />
      </>
    )
  }
  return (
    <div className="flex flex-col gap-6">
      <PageHeader title={t("Koşu")} actions={back} />
      {run.isPending ? (
        <LoadingSkeleton rows={6} />
      ) : run.isError ? (
        run.error instanceof ApiError && run.error.status === 404 ? (
          <EmptyState description={t("Koşu bulunamadı; saklama süresi dolmuş olabilir.")} action={back} />
        ) : (
          <ErrorState error={run.error} onRetry={() => run.refetch()} />
        )
      ) : (
        <RunTimeline run={run.data} />
      )}
    </div>
  )
}
