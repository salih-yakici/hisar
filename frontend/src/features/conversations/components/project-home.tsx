import { useTranslation } from "react-i18next"

import { GENERAL_VALUE } from "@/features/conversations/target"
import type { ChatSettings } from "@/features/conversations/types"
import { useMyConversations } from "@/lib/chat/hooks"
import { useProject } from "../hooks/use-projects"
import { lostProject } from "../project-access"
import { ChatHeader } from "./chat-header"
import { ChatSurface } from "./chat-surface"
import type { Crumb } from "./chat-title"
import { ProjectView } from "./project-view"

/**
 * Proje ekranının çerçevesi (KPA): konum ("Projeler › proje", sohbet açıkken "proje › sohbet"), aynı projede yeni sohbet
 * ve proje sayfası ya da sohbeti. Geçmiş paneli yok: projenin sohbetleri sayfada listelenir. Açık sohbet adreste
 * (`conversation`). Yalnızca projeler açıkken çizilir (`ProjectsGate`).
 */
export function ProjectHome({
  projectId,
  conversationId,
  settings,
  canShareOrg,
  onConversation,
  onAll,
  onGone,
  onLeft,
  onHome,
}: {
  projectId: string
  conversationId: string | null
  settings: ChatSettings
  /** Projeyi bütün kuruma açma izni */
  canShareOrg: boolean
  /** Projedeki sohbete; `null`: proje sayfasına (yeni sohbet) */
  onConversation: (id: string | null) => void
  /** Tüm projeler */
  onAll: () => void
  /** Proje artık yok (silindi ya da 404): Tüm projeler, geri tuşu bu adrese dönmez */
  onGone: () => void
  /** Projeden ayrıldı: Benimle paylaşılanlar, geri tuşu bu adrese dönmez */
  onLeft: () => void
  /** Genel sohbet (403'te; erişimi kalkan projenin sohbetinde yeni sohbet) */
  onHome: () => void
}) {
  const { t } = useTranslation()
  const history = useMyConversations()
  const name = useProject(projectId, true).data?.name
  const openPage = () => onConversation(null)
  const open = conversationId ? history.data?.find((c) => c.id === conversationId) : undefined
  const title = open?.title || t("Yeni sohbet")
  // Yazışırken erişim kalktı: sohbet ekranda kalır, proje adı ve projede yeni sohbet kalkar (PPY)
  const lost = lostProject(open, projectId)
  const crumbs: Crumb[] = lost
    ? [{ label: t("Projeler"), onClick: onAll }, { label: title }]
    : !name
      ? [{ label: t("Projeler") }] // yüklenene (ya da 404'te) yalnızca "Projeler"
      : conversationId
        ? [{ label: name, onClick: openPage }, { label: title }]
        : [{ label: t("Projeler"), onClick: onAll }, { label: name }]
  return (
    // Ekran yüksekliğine sabit (Sohbet ekranı gibi): yalnızca yazışma kayar, başlık satırı ekranda kalır
    <section className="flex h-[calc(100dvh-6.5rem)] min-w-0 flex-col gap-4 lg:h-[calc(100dvh-7.5rem)]">
      <h1 className="sr-only">{t("Projeler")}</h1>
      <ChatHeader crumbs={crumbs} onNew={lost ? onHome : openPage} canStartNew={conversationId !== null} />
      <div className="flex min-h-0 flex-1 flex-col overflow-y-auto md:pr-1">
        <ProjectView
          key={projectId}
          projectId={projectId}
          conversationId={conversationId}
          canShareOrg={canShareOrg}
          lost={lost}
          chat={({ key, ...slots }) => (
            <ChatSurface
              key={key}
              {...settings}
              {...slots}
              value={GENERAL_VALUE}
              conversationId={conversationId}
              onActive={onConversation}
              intro=""
              examples={[]}
            />
          )}
          onOpenConversation={(c) => onConversation(c.id)}
          onAll={onGone}
          onLeft={onLeft}
          onHome={onHome}
        />
      </div>
    </section>
  )
}
