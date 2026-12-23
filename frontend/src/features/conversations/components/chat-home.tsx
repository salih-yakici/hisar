import { useEffect, useId, useRef, useState } from "react"
import { PanelLeftCloseIcon } from "lucide-react"
import { cn } from "cn"
import { useTranslation } from "react-i18next"

import { Button } from "@/components/ui/button"
import { targetOf, type Conversation } from "@/lib/chat/api"
import { useMyConversations } from "@/lib/chat/hooks"
import { k } from "@/lib/i18n"
import { useSessionState } from "@/lib/session-state"
import { useProjectsEnabled, useTenantLimits } from "@/lib/tenant-limits/hooks"
import { ChatHeader } from "./chat-header"
import { ChatHistory } from "./chat-history"
import { ChatSidebar } from "./chat-sidebar"
import { ChatSurface } from "./chat-surface"
import type { Crumb } from "./chat-title"
import { TargetPicker } from "./target-picker"
import { GeneralOff, ProjectsOff } from "./project-parts"
import { ProjectsPage } from "./projects-page"
import { ProjectsPanel } from "./projects-panel"
import { ProjectView, type ProjectChatSlots } from "./project-view"
import { useProjects } from "@/features/conversations/hooks/use-projects"
import { introOf } from "@/features/conversations/intro"
import { GENERAL_VALUE, parseTarget, valueOf } from "@/features/conversations/target"
import { STORAGE_KEYS } from "@/lib/storage"
import type { ChatLocation, ChatSettings } from "@/features/conversations/types"

const asOpen = (raw: unknown) => (typeof raw === "boolean" ? raw : undefined)

const GENERAL_EXAMPLES = [
  k("Bu metni daha resmi bir dille yeniden yaz"),
  k("Toplantı notlarımı maddeler hâlinde özetle"),
  k("Bir müşteriye gecikme için özür e-postası taslağı yaz"),
]

/**
 * Sohbet ekranı (ADR-037, GSA): boşta ortada karşılama ve yazma alanı, ilk iletiden sonra yazma alanı altta; "kiminle"
 * seçimi yazma alanının alt çubuğunda. Geçmiş paneli varsayılan kapalı, düğmeyle açılır; açık / kapalı durumu sekmede
 * hatırlanır (K1); mobilde çekmece. Durum URL'de (`assistant`, `conversation`, `project`, `view`): paylaşılabilir, geri
 * tuşu çalışır. Kişisel projeler (KPA) genel sohbetin içinde; kurum kısıtı 0 ise gizli. Asistan listesi ve kurum ayarı
 * çağırandan (rota).
 */
export function ChatHome({
  value,
  conversationId,
  projectId = null,
  view = null,
  onNavigate,
  ...settings
}: ChatSettings & {
  value: string
  conversationId: string | null
  /** Açık kişisel proje (KPA) */
  projectId?: string | null
  view?: "projects" | null
  onNavigate: (next: ChatLocation) => void
}) {
  const { t } = useTranslation()
  const { generalEnabled, general, assistants } = settings
  const history = useMyConversations()
  // Masaüstü paneli sekmede hatırlanır (K1); mobil çekmece her açılışta yeniden
  const [historyOpen, setHistoryOpen] = useSessionState(STORAGE_KEYS.chatHistoryOpen, false, asOpen)
  const [drawerOpen, setDrawerOpen] = useState(false)
  const panelId = useId()
  const openButton = useRef<HTMLButtonElement>(null)
  const refocus = useRef(false)
  // Panel kapanınca odak açma düğmesine döner (düğme panel kapanınca çizilir)
  useEffect(() => {
    if (historyOpen || !refocus.current) return
    refocus.current = false
    openButton.current?.focus()
  }, [historyOpen])
  const closeHistory = () => {
    refocus.current = true
    setHistoryOpen(false)
  }
  // Projeler genel sohbetin içinde: kurumda kapalıysa yok (menü yok, adres 403 ekranı)
  const projectsOn = useProjectsEnabled()
  const projectsMax = useTenantLimits().projects_per_user
  const projects = useProjects(projectsOn)
  const projectName = (id: string) => projects.data?.find((p) => p.id === id)?.name
  const go = (next: ChatLocation) => (onNavigate(next), setDrawerOpen(false))
  const openProject = (id: string) => go({ assistant: GENERAL_VALUE, project: id })
  const openProjects = () => go({ assistant: GENERAL_VALUE, view: "projects" })
  const goHome = () => go({ assistant: GENERAL_VALUE })
  const target = parseTarget(value)
  const openConversation = (c: Conversation) =>
    go(
      c.project_id && projectsOn
        ? { assistant: GENERAL_VALUE, project: c.project_id, conversation: c.id }
        : { assistant: valueOf(targetOf(c)), conversation: c.id }
    )
  const startNew = () => onNavigate({ assistant: value })
  const labelOf = (c: Conversation) =>
    (c.project_id && projectsOn ? projectName(c.project_id) : undefined) ?? c.target_name ?? null
  const current = target.kind === "assistant" ? assistants.find((a) => a.id === target.id) : undefined
  const collectionName =
    target.kind === "collection"
      ? (history.data?.find((c) => c.target_kind === "collection" && c.target_id === target.id)?.target_name ?? null)
      : null

  const extra =
    target.kind === "collection"
      ? { value, label: t("Koleksiyon: {{name}}", { name: collectionName ?? t("Doküman asistanı") }) }
      : undefined
  const sidebar = (
    <ChatSidebar
      onNew={() => {
        startNew()
        setDrawerOpen(false)
      }}
      history={
        <ChatHistory activeId={conversationId} labelOf={labelOf} onOpen={openConversation} onCleared={startNew} />
      }
      projects={
        projectsOn && (
          <ProjectsPanel
            projects={projects.data}
            loading={projects.isPending}
            error={projects.error}
            onRetry={() => void projects.refetch()}
            max={projectsMax}
            activeId={view === null ? projectId : null}
            onOpen={openProject}
            onAll={openProjects}
          />
        )
      }
    />
  )
  const open = conversationId ? history.data?.find((c) => c.id === conversationId) : undefined
  const title = open?.title || t("Yeni sohbet")
  const inProject = projectsOn && projectId !== null && view === null
  // Başlıktaki "Yeni sohbet": projedeki sohbette aynı projede yeni sohbet (proje sayfası)
  const newChat = inProject ? () => onNavigate({ assistant: GENERAL_VALUE, project: projectId }) : startNew
  const currentProject = inProject ? projectName(projectId) : undefined
  const crumbs: Crumb[] =
    view === "projects" || (projectId !== null && !currentProject)
      ? [{ label: t("Projeler") }] // proje adı listeden; yüklenene (ya da 404'te) yalnızca "Projeler"
      : inProject && currentProject
        ? conversationId
          ? [{ label: currentProject, onClick: () => openProject(projectId) }, { label: title }]
          : [{ label: t("Projeler"), onClick: openProjects }, { label: currentProject }]
        : [{ label: title }]
  const chat = (slots?: ProjectChatSlots) => (
    <ChatSurface
      key={slots?.key ?? value}
      {...settings}
      value={value}
      projectId={slots?.projectId}
      conversationId={conversationId}
      onActive={(id) =>
        onNavigate(
          slots
            ? { assistant: GENERAL_VALUE, project: slots.projectId, conversation: id }
            : { assistant: value, conversation: id }
        )
      }
      intro={slots ? "" : introOf(t, target, assistants)}
      examples={
        slots ? [] : target.kind === "general" ? GENERAL_EXAMPLES.map((e) => t(e)) : (current?.example_questions ?? [])
      }
      welcome={
        slots ? (
          slots.welcome
        ) : (
          <h2 className="text-2xl font-semibold md:text-display">{t("Merhaba, bugün ne yapalım?")}</h2>
        )
      }
      tools={
        slots?.tools ?? (
          <TargetPicker
            value={value}
            generalEnabled={generalEnabled}
            generalDocuments={general?.documents ?? false}
            assistants={assistants}
            extra={extra}
            onPick={(next) => onNavigate({ assistant: next })}
          />
        )
      }
      afterComposer={slots?.afterComposer}
      onSend={slots?.onSend}
    />
  )

  return (
    // Ekran yüksekliğine sabit: geçmiş ve yazışma ayrı kaydırılır (kabuk başlığı + kenar boşluğu düşülür)
    <div
      className={cn(
        "grid h-[calc(100dvh-6.5rem)] lg:h-[calc(100dvh-7.5rem)]",
        historyOpen && "md:grid-cols-[17rem_minmax(0,1fr)] md:gap-6"
      )}
    >
      {historyOpen && (
        <aside id={panelId} aria-label={t("Sohbet geçmişi")} className="hidden min-h-0 flex-col gap-3 md:flex">
          <div className="flex items-center justify-between gap-2">
            <h2 className="text-card-title font-semibold">{t("Sohbetler")}</h2>
            <Button
              variant="ghost"
              size="icon"
              aria-label={t("Geçmişi kapat")}
              aria-expanded
              aria-controls={panelId}
              onClick={closeHistory}
            >
              <PanelLeftCloseIcon aria-hidden />
            </Button>
          </div>
          {sidebar}
        </aside>
      )}

      <section className="flex min-h-0 min-w-0 flex-col gap-4">
        <ChatHeader
          historyOpen={historyOpen}
          onOpenHistory={() => setHistoryOpen(true)}
          openButtonRef={openButton}
          drawerOpen={drawerOpen}
          onDrawerOpenChange={setDrawerOpen}
          sidebar={sidebar}
          crumbs={crumbs}
          onNew={startNew}
          onNewChat={newChat}
          canStartNew={conversationId !== null}
        />

        {/* Yalnızca yazışma kayar; başlık satırı (geçmiş, yeni sohbet) ekranda kalır */}
        <div className="flex min-h-0 flex-1 flex-col overflow-y-auto md:pr-1">
          {view === "projects" || projectId ? (
            !generalEnabled ? (
              // Genel sohbet kapalı: kurumun ilk asistanına (rota varsayılanı); asistan yoksa düğme yok
              <GeneralOff onBack={assistants[0] && (() => go({ assistant: assistants[0].id }))} />
            ) : !projectsOn ? (
              <ProjectsOff onBack={goHome} />
            ) : view === "projects" ? (
              <ProjectsPage
                projects={projects.data}
                loading={projects.isPending}
                error={projects.error}
                onRetry={() => void projects.refetch()}
                max={projectsMax}
                onOpen={openProject}
              />
            ) : (
              projectId && (
                <ProjectView
                  key={projectId}
                  projectId={projectId}
                  conversationId={conversationId}
                  chat={chat}
                  onOpenConversation={openConversation}
                  onAll={openProjects}
                  onHome={goHome}
                />
              )
            )
          ) : (
            chat()
          )}
        </div>
      </section>
    </div>
  )
}
