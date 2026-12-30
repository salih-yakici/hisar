import { Link, createFileRoute } from "@tanstack/react-router"
import { ArrowLeftIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { PageHeader } from "@/components/shared/page-header"
import { StatusBadge } from "@/components/shared/status-badge"
import { Button } from "@/components/ui/button"
import { useMe } from "@/features/auth/hooks/use-me"
import { RunTimeline } from "@/features/analytics/components/run-timeline"
import { useRun, useRunContent } from "@/features/analytics/hooks/use-runs"
import { FINISHES, finishOf, runIntro } from "@/features/analytics/runs"
import { useDocumentTitle } from "@/hooks/use-document-title"
import { ApiError } from "@/lib/api-error"
import { lookup } from "@/lib/lookup"
import { can } from "@/lib/permissions"

export const Route = createFileRoute("/_app/analytics_/runs/$runId")({ component: RunPage })

function RunPage() {
  const { t } = useTranslation()
  useDocumentTitle(t("Koşu"))
  const { runId } = Route.useParams()
  const me = useMe()
  const canManage = can(me, "analytics.view")
  const run = useRun(runId)
  const canSeeContent = can(me, "analytics.run_detail.view")
  // Her istek denetim kaydına yazılır: koşu ekranda görünecekse istenir
  const content = useRunContent(runId, canManage && canSeeContent && run.isSuccess)
  const back = (
    <Button asChild variant="ghost" size="sm">
      <Link to="/analytics/runs">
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
  const finish = run.data && (lookup(FINISHES, finishOf(run.data)) ?? FINISHES.error)
  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title={run.data?.assistant_name ?? t("Koşu")}
        description={run.data && runIntro(run.data)}
        actions={
          <>
            {finish && <StatusBadge tone={finish.tone}>{t(finish.label)}</StatusBadge>}
            {back}
          </>
        }
      />
      {run.isPending ? (
        <LoadingSkeleton rows={6} />
      ) : run.isError ? (
        run.error instanceof ApiError && run.error.status === 404 ? (
          <EmptyState description={t("Koşu bulunamadı; saklama süresi dolmuş olabilir.")} action={back} />
        ) : (
          <ErrorState error={run.error} onRetry={() => run.refetch()} />
        )
      ) : (
        <RunTimeline
          run={run.data}
          content={canSeeContent ? content : undefined}
          canOpenSettings={can(me, "analytics.run_detail.settings")}
        />
      )}
    </div>
  )
}
