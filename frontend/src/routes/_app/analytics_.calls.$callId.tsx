import { Link, createFileRoute } from "@tanstack/react-router"
import { ArrowLeftIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { PageHeader } from "@/components/shared/page-header"
import { Button } from "@/components/ui/button"
import { useAssistants } from "@/features/assistants/hooks/use-assistants"
import { useMe } from "@/features/auth/hooks/use-me"
import { CallDetail } from "@/features/analytics/components/call-detail"
import { useCall } from "@/features/analytics/hooks/use-calls"
import { useDocumentTitle } from "@/hooks/use-document-title"
import { ApiError } from "@/lib/api-error"
import { can } from "@/lib/permissions"
import { BUILTIN_ASSISTANTS } from "@/lib/builtin-assistants"

export const Route = createFileRoute("/_app/analytics_/calls/$callId")({ component: CallPage })

/** Sesli görüşmenin ayrıntısı (SES S6b): transkript ve analiz. Açmak denetim kaydı yazar (sunucu). */
function CallPage() {
  const { t } = useTranslation()
  // Yerleşik asistanın okunur adı (genel sohbette sesli görüşme, GSA)
  const builtinName = (slug: string) => {
    const builtin = BUILTIN_ASSISTANTS.find((b) => b.slug === slug)
    return builtin ? t(builtin.key) : undefined
  }
  useDocumentTitle(t("Sesli görüşme"))
  const { callId } = Route.useParams()
  const me = useMe()
  const canManage = can(me, "voice.calls.view")
  const assistants = useAssistants()
  const call = useCall(callId)
  const back = (
    <Button asChild variant="ghost" size="sm">
      <Link to="/analytics/calls">
        <ArrowLeftIcon aria-hidden /> {t("Sesli görüşmeler")}
      </Link>
    </Button>
  )
  if (!canManage) {
    return (
      <>
        <PageHeader title={t("Sesli görüşme")} />
        <EmptyState description={t("Sesli görüşmeleri kurum yöneticileri görür.")} />
      </>
    )
  }
  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title={t("Sesli görüşme")}
        description={t("Bu sayfayı açman denetim kaydına yazılır.")}
        actions={back}
      />
      {call.isPending ? (
        <LoadingSkeleton rows={6} />
      ) : call.isError ? (
        call.error instanceof ApiError && call.error.status === 404 ? (
          <EmptyState description={t("Görüşme bulunamadı.")} action={back} />
        ) : (
          <ErrorState error={call.error} onRetry={() => call.refetch()} />
        )
      ) : (
        <CallDetail
          call={call.data}
          assistantName={
            assistants.data?.find((a) => a.slug === call.data.assistant)?.name ??
            builtinName(call.data.assistant) ??
            call.data.assistant
          }
        />
      )}
    </div>
  )
}
