import { useEffect } from "react"
import { createFileRoute, redirect, useLocation, useNavigate } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"
import { z } from "zod"

import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { PageHeader } from "@/components/shared/page-header"
import { loadSessionOwner } from "@/features/auth/session-owner"
import { ChatHome } from "@/features/conversations/components/chat-home"
import { GENERAL_VALUE } from "@/features/conversations/target"
import { useDocumentTitle } from "@/hooks/use-document-title"
import { rememberSelection, restoreSelection } from "@/lib/chat/last-selection"
import { clearSession, useSessionOwner } from "@/lib/session-state"
import { STORAGE_KEYS } from "@/lib/storage"
import { useChatSetup } from "./-chat/use-chat-setup"

declare module "@tanstack/react-router" {
  interface HistoryState {
    /** Sohbet hatırlanan konumdan açıldı (bağlantıyla değil): konuşma silinmişse hata değil boş sohbet (SSD) */
    restoredChat?: boolean
  }
}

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
  beforeLoad: async ({ search: { assistant, project, view, conversation }, context }) => {
    if (view === "projects") throw redirect({ to: "/projects", replace: true })
    if (project)
      throw redirect({
        to: "/projects/$projectId",
        params: { projectId: project },
        search: { conversation },
        replace: true,
      })
    if (assistant || conversation) return
    // Menüden dönünce kaldığı yer. Yalnız okur: fareyle gelince ön yükleme de burayı çalıştırır
    const last = restoreSelection(STORAGE_KEYS.chatLast, {}, await loadSessionOwner(context.queryClient))
    if (last) throw redirect({ to: "/chat", search: last, state: { restoredChat: true }, replace: true })
  },
  component: ChatPage,
})

/** Sohbet (ADR-037): herkes için; üyeler girişte buraya düşer. Genel asistan + kurumun asistanları. */
function ChatPage() {
  const { t } = useTranslation()
  useDocumentTitle(t("Sohbet"))
  const { assistant, conversation } = Route.useSearch()
  const navigate = useNavigate({ from: Route.fullPath })
  const restored = useLocation({ select: (l) => l.state.restoredChat === true })
  const owner = useSessionOwner()
  const setup = useChatSetup()
  const settings = setup.status === "ready" ? setup.settings : undefined
  const fallback = settings?.generalEnabled ? GENERAL_VALUE : settings?.assistants[0]?.id
  // Kapatılmış genel asistan ya da silinmiş asistan bağlantısı: varsayılana düş
  const known =
    !!assistant &&
    (assistant === GENERAL_VALUE
      ? !!settings?.generalEnabled
      : assistant.startsWith("collection:") || !!settings?.assistants.some((a) => a.id === assistant))
  const value = known ? assistant : (fallback ?? GENERAL_VALUE)
  // Ekranda açık olan hatırlanır; adresteki asistan tanınmıyorsa hatırlanan silinir (liste gelmeden karar verilmez)
  const ready = settings !== undefined
  useEffect(() => {
    if (!ready || (!assistant && !conversation)) return
    if (assistant && !known) clearSession(STORAGE_KEYS.chatLast, owner)
    else rememberSelection(STORAGE_KEYS.chatLast, { assistant: value, conversation }, owner)
  }, [ready, assistant, known, value, conversation, owner])
  if (setup.status === "pending") return <LoadingSkeleton rows={4} />
  if (setup.status === "error") return <ErrorState error={setup.error} onRetry={setup.retry} />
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
  return (
    <div className="flex flex-col gap-4">
      <h1 className="sr-only">{t("Sohbet")}</h1>
      <ChatHome
        value={value}
        // Hatırlanan asistan artık yoksa konuşması varsayılan asistana taşınmaz
        conversationId={(restored && !known ? undefined : conversation) ?? null}
        onMissing={restored ? () => void navigate({ search: { assistant: value }, replace: true }) : undefined}
        onNavigate={(next) =>
          void navigate({
            search: next,
            // Hedef seçimi adresi değiştirir; konuşmaya geri tuşuyla dönülebilir. Parametresiz adres geçmişte kalmaz:
            // Geri oraya dönünce hatırlanan aynı sohbet açılırdı
            replace: !next.conversation || next.conversation === conversation || (!assistant && !conversation),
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
