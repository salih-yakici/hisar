import { createFileRoute, useNavigate } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"
import { z } from "zod"

import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { ProjectsGate } from "@/features/conversations/components/projects-gate"
import { ProjectsPage } from "@/features/conversations/components/projects-page"
import { PROJECT_TABS } from "@/features/conversations/types"
import { useDocumentTitle } from "@/hooks/use-document-title"
import { useChatSetup } from "./-chat/use-chat-setup"

export const Route = createFileRoute("/_app/projects")({
  component: AllProjectsPage,
  // tab: açık sekme; yoksa Projelerim
  validateSearch: z.object({ tab: z.enum(PROJECT_TABS).optional().catch(undefined) }),
})

/** Tüm projeler (KPA, PPY): kişinin projeleri, onunla paylaşılanlar, kuruma açık olanlar; kurumda kapalıysa nedeni. */
function AllProjectsPage() {
  const { t } = useTranslation()
  useDocumentTitle(t("Projeler"))
  const { tab } = Route.useSearch()
  const navigate = useNavigate({ from: Route.fullPath })
  const setup = useChatSetup()
  if (setup.status === "pending") return <LoadingSkeleton rows={4} />
  if (setup.status === "error") return <ErrorState error={setup.error} onRetry={setup.retry} />
  return (
    <ProjectsGate
      settings={setup.settings}
      onChat={(assistant) => void navigate({ to: "/chat", search: { assistant }, replace: true })}
    >
      <ProjectsPage
        tab={tab ?? "mine"}
        onTab={(next) => void navigate({ search: { tab: next === "mine" ? undefined : next }, replace: true })}
        onOpen={(projectId) => void navigate({ to: "/projects/$projectId", params: { projectId } })}
      />
    </ProjectsGate>
  )
}
