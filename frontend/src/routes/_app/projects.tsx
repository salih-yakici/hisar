import { createFileRoute, useNavigate } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"

import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { ProjectsGate } from "@/features/conversations/components/projects-gate"
import { ProjectsPage } from "@/features/conversations/components/projects-page"
import { useDocumentTitle } from "@/hooks/use-document-title"
import { useChatSetup } from "./-chat/use-chat-setup"

export const Route = createFileRoute("/_app/projects")({ component: AllProjectsPage })

/** Tüm projeler (KPA): kişinin projeleri; kurumda kapalıysa nedeni. */
function AllProjectsPage() {
  const { t } = useTranslation()
  useDocumentTitle(t("Projeler"))
  const navigate = useNavigate()
  const setup = useChatSetup()
  if (setup.status === "pending") return <LoadingSkeleton rows={4} />
  if (setup.status === "error") return <ErrorState error={setup.error} onRetry={setup.retry} />
  return (
    <ProjectsGate
      settings={setup.settings}
      onChat={(assistant) => void navigate({ to: "/chat", search: { assistant }, replace: true })}
    >
      <ProjectsPage onOpen={(projectId) => void navigate({ to: "/projects/$projectId", params: { projectId } })} />
    </ProjectsGate>
  )
}
