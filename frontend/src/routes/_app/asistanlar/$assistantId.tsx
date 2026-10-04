import { Link, createFileRoute } from "@tanstack/react-router"

import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { Button } from "@/components/ui/button"
import { AssistantEditor } from "@/features/assistants/components/assistant-editor"
import { useAssistant } from "@/features/assistants/hooks/use-assistants"
import { useMe } from "@/features/auth/hooks/use-me"
import { useDocumentTitle } from "@/hooks/use-document-title"
import { ApiError } from "@/lib/api-error"

export const Route = createFileRoute("/_app/asistanlar/$assistantId")({
  component: AssistantPage,
})

function AssistantPage() {
  const { assistantId } = Route.useParams()
  const me = useMe()
  const assistant = useAssistant(assistantId)
  useDocumentTitle(assistant.data?.name ?? "Asistan")
  const canManage = me.role === "owner" || me.role === "admin"
  if (assistant.isPending) return <LoadingSkeleton rows={5} />
  if (assistant.isError) {
    if (assistant.error instanceof ApiError && assistant.error.status === 404) {
      return (
        <EmptyState
          description="Bu asistan bulunamadı: silinmiş ya da erişimin yok."
          action={
            <Button asChild variant="outline">
              <Link to="/asistanlar">Asistanlara dön</Link>
            </Button>
          }
        />
      )
    }
    return <ErrorState error={assistant.error} onRetry={() => assistant.refetch()} />
  }
  // key: başka asistana geçince form temiz başlar
  return <AssistantEditor key={assistant.data.id} assistant={assistant.data} canManage={canManage} />
}
