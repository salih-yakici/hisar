import { createFileRoute, useNavigate } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"
import { z } from "zod"

import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { ProjectHome } from "@/features/conversations/components/project-home"
import { ProjectsGate } from "@/features/conversations/components/projects-gate"
import { GENERAL_VALUE } from "@/features/conversations/target"
import { useMe } from "@/features/auth/hooks/use-me"
import { useDocumentTitle } from "@/hooks/use-document-title"
import { can } from "@/lib/permissions"
import { useChatSetup } from "./-chat/use-chat-setup"

export const Route = createFileRoute("/_app/projects_/$projectId")({
  component: ProjectPage,
  // conversation: projede açık sohbet; yoksa proje sayfası
  validateSearch: z.object({ conversation: z.string().uuid().optional().catch(undefined) }),
})

/** Proje (KPA; paylaşılan da, PPY): sayfası ya da (konuşmayla) sohbeti. */
function ProjectPage() {
  const { t } = useTranslation()
  useDocumentTitle(t("Projeler"))
  const { projectId } = Route.useParams()
  const { conversation } = Route.useSearch()
  const navigate = useNavigate({ from: Route.fullPath })
  const me = useMe()
  const setup = useChatSetup()
  if (setup.status === "pending") return <LoadingSkeleton rows={4} />
  if (setup.status === "error") return <ErrorState error={setup.error} onRetry={setup.retry} />
  // Kapalı ya da silinmiş adres geçmişte kalmaz
  const toChat = (assistant: string) => void navigate({ to: "/chat", search: { assistant }, replace: true })
  return (
    <ProjectsGate settings={setup.settings} onChat={toChat}>
      <ProjectHome
        projectId={projectId}
        conversationId={conversation ?? null}
        settings={setup.settings}
        canShareOrg={can(me, "conversations.projects.share_org")}
        onConversation={(id) =>
          void navigate({ search: { conversation: id ?? undefined }, replace: (id ?? undefined) === conversation })
        }
        onAll={() => void navigate({ to: "/projects" })}
        onGone={() => void navigate({ to: "/projects", replace: true })}
        onLeft={() => void navigate({ to: "/projects", search: { tab: "shared" }, replace: true })}
        onHome={() => toChat(GENERAL_VALUE)}
      />
    </ProjectsGate>
  )
}
