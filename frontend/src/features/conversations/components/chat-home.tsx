import { useEffect, useId, useRef, useState } from "react"
import { HistoryIcon, PanelLeftCloseIcon, PanelLeftOpenIcon, PlusIcon } from "lucide-react"
import { cn } from "cn"
import { useTranslation } from "react-i18next"

import { AssistantAvatar } from "@/components/shared/assistant-avatar"
import { Button } from "@/components/ui/button"
import { SidePanel, SidePanelDescription, SidePanelHeader, SidePanelTitle } from "@/components/shared/side-panel"
import { targetOf, type Conversation } from "@/lib/chat/api"
import { useMyConversations } from "@/lib/chat/hooks"
import { k } from "@/lib/i18n"
import { useSessionState } from "@/lib/session-state"
import type { VoiceTicket } from "@/lib/voice-call/transport"
import { useTenantLimits } from "@/lib/tenant-limits/hooks"
import { ChatHistory } from "./chat-history"
import { ChatSidebar } from "./chat-sidebar"
import { ChatTitle, type Crumb } from "./chat-title"
import { TargetChat } from "./target-chat"
import { TargetPicker } from "./target-picker"
import { GeneralOff, ProjectsOff } from "./project-parts"
import { ProjectsPage } from "./projects-page"
import { ProjectsPanel } from "./projects-panel"
import { ProjectView, type ProjectChatSlots } from "./project-view"
import { useProjects } from "@/features/conversations/hooks/use-projects"
import { chatImages } from "@/lib/chat/images"
import { introOf } from "@/features/conversations/intro"
import { GENERAL_VALUE, parseTarget, valueOf } from "@/features/conversations/target"
import { GENERAL_ASSISTANT, DOCUMENT_ASSISTANT } from "@/lib/builtin-assistants"
import { STORAGE_KEYS } from "@/lib/storage"
import type { ChatAssistant, ChatLocation, GeneralChatCapabilities } from "@/features/conversations/types"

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
  generalEnabled,
  general,
  assistants,
  notice,
  attachmentMax = 3,
  startVoice,
  startGeneralVoice,
  dictation = false,
  voiceRetentionDays = 30,
  imageInput = false,
}: {
  value: string
  conversationId: string | null
  /** Açık kişisel proje (KPA) */
  projectId?: string | null
  view?: "projects" | null
  onNavigate: (next: ChatLocation) => void
  generalEnabled: boolean
  /** Genel sohbetin yetenekleri; yoksa (okunamadı) dosya eklenmez */
  general?: GeneralChatCapabilities
  assistants: ChatAssistant[]
  /** Soru konuları açıksa çalışana not (ADR-033); genel asistanın soruları saklanmaz, orada gösterilmez */
  notice?: string
  /** İleti başına en çok ek (kurum kısıtı, ADR-038) */
  attachmentMax?: number
  /** Sesli görüşme bileti (SES S6); yalnızca ses kanalı açık asistanda kullanılır */
  startVoice?: (assistantId: string) => Promise<VoiceTicket>
  /** Genel sohbette sesli görüşme bileti (GSA Kabul 5); yalnızca kurum anahtarı açık ve kişinin ses izni varken verilir */
  startGeneralVoice?: () => Promise<VoiceTicket>
  /** Mikrofonla yazdırma (GSA Kabul 4): ses izni var ve konuşma tanıma kurulumda açık */
  dictation?: boolean
  /** Sesli görüşmenin yazısının saklama süresi (kurum kısıtı, S6b) */
  voiceRetentionDays?: number
  /** Kurumda sohbette resim açık (GR, `limits.image_input_allowed`) */
  imageInput?: boolean
}) {
  const { t } = useTranslation()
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
  // Projeler genel sohbetin içinde: kurum kısıtı 0 ya da genel asistan kapalıysa yok (menü yok, adres 403 ekranı)
  const projectsMax = useTenantLimits().projects_per_user
  const projectsOn = generalEnabled && projectsMax > 0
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
  const speakerName =
    target.kind === "general"
      ? t("Genel asistan")
      : target.kind === "collection"
        ? t("Doküman asistanı")
        : (current?.name ?? t("Asistan"))
  const speakerAvatar = (size: "sm" | "md" | "xl") => (
    <AssistantAvatar
      avatar={current?.avatar}
      seed={
        target.kind === "general"
          ? GENERAL_ASSISTANT
          : target.kind === "collection"
            ? DOCUMENT_ASSISTANT
            : (current?.slug ?? value)
      }
      name={speakerName}
      assistantId={current?.id}
      size={size}
    />
  )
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
  const startCall =
    target.kind === "general"
      ? startGeneralVoice
      : current?.voice && startVoice
        ? () => startVoice(current.id)
        : undefined
  const voice = startCall && {
    start: startCall,
    orb: speakerAvatar("xl"),
    note:
      target.kind === "general"
        ? t(
            "Genel sohbetin sesli görüşmesi belge araması ve öteki yetenekler olmadan çalışır ve bu sohbete yazılmaz; yazısı denetim için {{days}} gün saklanır ve kurumunda görüşme kayıtlarını görme yetkisi olanlar okuyabilir, ses saklanmaz.",
            { days: voiceRetentionDays }
          )
        : t(
            "Sesli görüşme yayındaki sürümle yapılır ve bu sohbete yazılmaz; yazısı denetim için {{days}} gün saklanır, ses saklanmaz.",
            { days: voiceRetentionDays }
          ),
    // Yazdırma mikrofonunun yanında ayırt edilsin: dalga simgesi, "Sesli görüşme başlat"
    call: true,
  }
  // Görüşme düğmesine basmadan önce görünür: yazının saklandığı ve kimin okuyabildiği (security şart 10)
  const generalVoiceNotice = startGeneralVoice
    ? t(
        "Sesli görüşmenin yazısı denetim için {{days}} gün saklanır; kurumunda görüşme kayıtlarını görme yetkisi olanlar okuyabilir.",
        { days: voiceRetentionDays }
      )
    : undefined
  const open = conversationId ? history.data?.find((c) => c.id === conversationId) : undefined
  const title = open?.title || t("Yeni sohbet")
  const inProject = projectsOn && projectId !== null && view === null
  const currentProject = inProject ? projectName(projectId) : undefined
  const crumbs: Crumb[] =
    view === "projects" || (projectId !== null && !currentProject)
      ? [{ label: t("Projeler") }] // proje adı listeden; yüklenene (ya da 404'te) yalnızca "Projeler"
      : inProject && currentProject
        ? conversationId
          ? [{ label: currentProject, onClick: () => openProject(projectId) }, { label: title }]
          : [{ label: t("Projeler"), onClick: openProjects }, { label: currentProject }]
        : [{ label: title }]
  // Kurum projeleri kapattıysa eski proje sohbeti talimatsız sürer (devamda yalnızca conversation_id gider)
  // Yalnızca kısıt 0 nedeniyle (genel sohbet kapalıysa neden o; projeyle ilgili şerit yok)
  const orphan = generalEnabled && !projectsOn && !!open?.project_id
  const chat = (slots?: ProjectChatSlots) => (
    <TargetChat
      key={slots?.key ?? value}
      target={slots ? { kind: "general", projectId: slots.projectId } : target}
      conversationId={conversationId}
      onActive={(id) =>
        onNavigate(
          slots
            ? { assistant: GENERAL_VALUE, project: slots.projectId, conversation: id }
            : { assistant: value, conversation: id }
        )
      }
      onNew={slots ? () => onNavigate({ assistant: GENERAL_VALUE, project: slots.projectId }) : startNew}
      intro={slots ? "" : introOf(t, target, assistants, general?.documents ?? false)}
      examples={
        slots ? [] : target.kind === "general" ? GENERAL_EXAMPLES.map((e) => t(e)) : (current?.example_questions ?? [])
      }
      notice={target.kind === "general" ? generalVoiceNotice : notice}
      attachmentMax={attachmentMax}
      // Genel hedefte ek ve ham dosya kurum anahtarından: dosya ekleme kapalıysa ek düğmesi yok (GY kabul 1)
      attach={target.kind !== "general" || !!general?.file_upload}
      rawUpload={target.kind === "general" ? !!(general?.code_exec && general.file_upload) : !!current?.code_exec}
      images={chatImages(target.kind === "general" ? general?.image_input : current?.image_input, imageInput)}
      speaker={{ name: speakerName, avatar: speakerAvatar("sm") }}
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
      banner={
        orphan && (
          <p role="status" className="rounded-md bg-warning/10 px-2.5 py-1.5 text-label text-warning">
            {t(
              "Bu sohbet bir projede açılmıştı; kurumun projeleri kapattığı için proje talimatı artık cevaplara eklenmiyor. Sohbete devam edebilirsin."
            )}
          </p>
        )
      }
      voice={voice}
      dictation={dictation}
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
        <div className="flex items-center gap-2">
          {!historyOpen && (
            <Button
              ref={openButton}
              variant="outline"
              size="sm"
              className="hidden md:inline-flex"
              // Panel kapalıyken sayfada yok: aria-controls yalnızca açıkken (paneldeki kapat düğmesinde)
              aria-expanded={false}
              onClick={() => setHistoryOpen(true)}
            >
              <PanelLeftOpenIcon aria-hidden /> {t("Geçmiş")}
            </Button>
          )}
          <SidePanel
            plain
            open={drawerOpen}
            onOpenChange={setDrawerOpen}
            side="left"
            className="flex w-full flex-col gap-0 sm:max-w-sm"
            trigger={
              <Button variant="outline" size="icon" className="size-11 md:hidden" aria-label={t("Geçmişi aç")}>
                <HistoryIcon aria-hidden />
              </Button>
            }
          >
            <SidePanelHeader>
              <SidePanelTitle>{t("Sohbetler")}</SidePanelTitle>
              <SidePanelDescription>
                {t("Sohbetlerini yalnızca sen görürsün; kurum yöneticisi de göremez.")}
              </SidePanelDescription>
            </SidePanelHeader>
            <div className="flex min-h-0 flex-1 flex-col px-4 pb-4">{sidebar}</div>
          </SidePanel>
          <ChatTitle crumbs={crumbs} />
          <Button
            variant="ghost"
            size="icon"
            className="size-11 md:hidden"
            aria-label={t("Yeni sohbet")}
            onClick={startNew}
          >
            <PlusIcon aria-hidden />
          </Button>
        </div>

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
