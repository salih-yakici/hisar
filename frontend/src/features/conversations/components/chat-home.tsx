import { useEffect, useId, useRef, useState } from "react"
import { PanelLeftCloseIcon } from "lucide-react"
import { cn } from "cn"
import { useTranslation } from "react-i18next"

import { Button } from "@/components/ui/button"
import { targetOf, type Conversation } from "@/lib/chat/api"
import { useMyConversations } from "@/lib/chat/hooks"
import { k } from "@/lib/i18n"
import { useSessionState } from "@/lib/session-state"
import { useProjectsEnabled } from "@/lib/tenant-limits/hooks"
import { ChatHeader } from "./chat-header"
import { ChatHistory } from "./chat-history"
import { ChatSidebar } from "./chat-sidebar"
import { ChatSurface } from "./chat-surface"
import { ChatWelcome } from "./chat-welcome"
import { TargetPicker } from "./target-picker"
import { introOf } from "@/features/conversations/intro"
import { parseTarget, valueOf } from "@/features/conversations/target"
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
 * seçimi yazma kutusunun altındaki satırda (GDS). Geçmiş paneli varsayılan kapalı, düğmeyle açılır; açık / kapalı durumu sekmede
 * hatırlanır (K1); mobilde çekmece. Durum URL'de (`assistant`, `conversation`): paylaşılabilir, geri tuşu çalışır.
 * Kişisel projeler (KPA) kendi sayfalarında; geçmişteki proje sohbeti proje adıyla görünür. Asistan listesi ve kurum
 * ayarı çağırandan (rota).
 */
export function ChatHome({
  value,
  conversationId,
  onNavigate,
  onMissing,
  onOpenProjectChat,
  ...settings
}: ChatSettings & {
  value: string
  conversationId: string | null
  onNavigate: (next: ChatLocation) => void
  /** Verilirse açık konuşma bulunamayınca hata yerine çağrılır (`TargetChat`) */
  onMissing?: () => void
  /** Geçmişten proje sohbeti: kendi projesinde açılır (KPA, PJY) */
  onOpenProjectChat: (projectId: string, conversationId: string) => void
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
  // Kurumda projeler kapalıysa proje adı gösterilmez; eski proje sohbeti bu ekranda, hedef adıyla
  const projectsOn = useProjectsEnabled()
  const target = parseTarget(value)
  // Hedef bu ekranda değişti: önceki hedefin yarım kalan yeni sohbeti geri seçilince gelmez (sayfadan dönünce gelir)
  const [seen, setSeen] = useState(value)
  const [asked, setAsked] = useState(false)
  if (seen !== value) {
    setSeen(value)
    setAsked(true)
  }
  const openConversation = (c: Conversation) => {
    if (c.project_id && projectsOn) onOpenProjectChat(c.project_id, c.id)
    else onNavigate({ assistant: valueOf(targetOf(c)), conversation: c.id })
    setDrawerOpen(false)
  }
  const startNew = () => onNavigate({ assistant: value })
  const labelOf = (c: Conversation) => (projectsOn ? c.project_name : undefined) ?? c.target_name ?? null
  const current = target.kind === "assistant" ? assistants.find((a) => a.id === target.id) : undefined
  const collectionName =
    target.kind === "collection"
      ? (history.data?.find((c) => c.target_kind === "collection" && c.target_id === target.id)?.target_name ?? null)
      : null

  const extra =
    target.kind === "collection"
      ? { value, label: t("Koleksiyon: {{name}}", { name: collectionName ?? t("Doküman asistanı") }) }
      : undefined
  const canStartNew = conversationId !== null
  const sidebar = (
    <ChatSidebar
      onNew={() => {
        startNew()
        setDrawerOpen(false)
      }}
      canStartNew={canStartNew}
      history={
        <ChatHistory activeId={conversationId} labelOf={labelOf} onOpen={openConversation} onCleared={startNew} />
      }
    />
  )
  const open = conversationId ? history.data?.find((c) => c.id === conversationId) : undefined
  const title = open?.title || t("Yeni sohbet")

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
          crumbs={[{ label: title }]}
          onNew={startNew}
          canStartNew={canStartNew}
        />

        {/* Yalnızca yazışma kayar; başlık satırı (geçmiş, yeni sohbet) ekranda kalır */}
        <div className="flex min-h-0 flex-1 flex-col overflow-y-auto md:pr-1">
          <ChatSurface
            key={value}
            {...settings}
            value={value}
            conversationId={conversationId}
            asked={asked}
            onMissing={onMissing}
            onActive={(id) => onNavigate({ assistant: value, conversation: id })}
            intro={introOf(t, target, assistants)}
            examples={
              target.kind === "general" ? GENERAL_EXAMPLES.map((e) => t(e)) : (current?.example_questions ?? [])
            }
            welcome={<ChatWelcome general={target.kind === "general"} />}
            tools={
              <TargetPicker
                value={value}
                generalEnabled={generalEnabled}
                generalDocuments={general?.documents ?? false}
                assistants={assistants}
                extra={extra}
                onPick={(next) => onNavigate({ assistant: next })}
              />
            }
          />
        </div>
      </section>
    </div>
  )
}
