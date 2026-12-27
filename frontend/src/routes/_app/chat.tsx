import { createFileRoute, redirect, useNavigate } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"
import { z } from "zod"

import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { PageHeader } from "@/components/shared/page-header"
import { ChatHome } from "@/features/conversations/components/chat-home"
import { GENERAL_VALUE } from "@/features/conversations/target"
import { useDocumentTitle } from "@/hooks/use-document-title"
import { useChatSetup } from "./-chat/use-chat-setup"

const searchSchema = z.object({
  /** genel | <asistan kimliği> | collection:<kimlik> */
  assistant: z.string().max(60).optional().catch(undefined),
  /** açık konuşma */
  conversation: z.string().uuid().optional().catch(undefined),
  // Projelerin eski adresleri (PJY): yalnızca yönlendirme için okunur
  project: z.string().uuid().optional().catch(undefined),
  view: z.enum(["projects"]).optional().catch(undefined),
})

export const Route = createFileRoute("/_app/chat")({
  validateSearch: searchSchema,
  // Projeler kendi adresinde (/projects); eski bağlantılar çalışsın, geri tuşu eski adrese takılmasın
  beforeLoad: ({ search: { project, view, conversation } }) => {
    if (view === "projects") throw redirect({ to: "/projects", replace: true })
    if (project)
      throw redirect({
        to: "/projects/$projectId",
        params: { projectId: project },
        search: { conversation },
        replace: true,
      })
  },
  component: ChatPage,
})

/** Sohbet (ADR-037): herkes için; üyeler girişte buraya düşer. Genel asistan + kurumun asistanları. */
function ChatPage() {
  const { t } = useTranslation()
  useDocumentTitle(t("Sohbet"))
  const { assistant, conversation } = Route.useSearch()
  const navigate = useNavigate({ from: Route.fullPath })
  const setup = useChatSetup()
  if (setup.status === "pending") return <LoadingSkeleton rows={4} />
  if (setup.status === "error") return <ErrorState error={setup.error} onRetry={setup.retry} />
  const { generalEnabled, assistants } = setup.settings
  const fallback = generalEnabled ? GENERAL_VALUE : assistants[0]?.id
  if (!fallback && !assistant) {
    return (
      <>
        <PageHeader title={t("Sohbet")} />
        <EmptyState
          description={t(
            "Kurumunda şu an kullanılabilir bir asistan yok. Kurum yöneticin genel asistanı açabilir ya da bir asistan oluşturabilir."
          )}
        />
      </>
    )
  }
  // Kapatılmış genel asistan ya da silinmiş asistan bağlantısı: varsayılana düş
  const known =
    assistant &&
    (assistant === GENERAL_VALUE
      ? generalEnabled
      : assistant.startsWith("collection:") || assistants.some((a) => a.id === assistant))
  const value = known ? assistant : (fallback ?? GENERAL_VALUE)
  return (
    <div className="flex flex-col gap-4">
      <h1 className="sr-only">{t("Sohbet")}</h1>
      <ChatHome
        value={value}
        conversationId={conversation ?? null}
        onNavigate={(next) =>
          void navigate({
            search: next,
            // Hedef seçimi adresi değiştirir; konuşmaya geri tuşuyla dönülebilir
            replace: !next.conversation || next.conversation === conversation,
          })
        }
        onOpenProjectChat={(projectId, id) =>
          void navigate({ to: "/projects/$projectId", params: { projectId }, search: { conversation: id } })
        }
        {...setup.settings}
      />
    </div>
  )
}
