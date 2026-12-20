import { useEffect, useId, useRef, useState } from "react"
import { HistoryIcon, PanelLeftCloseIcon, PanelLeftOpenIcon, PlusIcon } from "lucide-react"
import { cn } from "cn"
import { useTranslation } from "react-i18next"

import { AssistantAvatar } from "@/components/shared/assistant-avatar"
import { Button } from "@/components/ui/button"
import { SidePanel, SidePanelDescription, SidePanelHeader, SidePanelTitle } from "@/components/shared/side-panel"
import { targetOf, type Conversation, type ConversationTarget } from "@/lib/chat/api"
import { useDeleteAllConversations, useDeleteConversation, useMyConversations } from "@/lib/chat/hooks"
import { k } from "@/lib/i18n"
import { asString, useSessionState } from "@/lib/session-state"
import type { VoiceTicket } from "@/lib/voice-call/transport"
import { ConversationList } from "./conversation-list"
import { ChatSidebar } from "./chat-sidebar"
import { TargetChat } from "./target-chat"
import { TargetPicker } from "./target-picker"
import { fold } from "@/features/conversations/fold"
import { chatImages } from "@/lib/chat/images"
import { introOf } from "@/features/conversations/intro"
import { GENERAL_VALUE } from "@/features/conversations/target"
import { GENERAL_ASSISTANT, DOCUMENT_ASSISTANT } from "@/lib/builtin-assistants"
import { STORAGE_KEYS } from "@/lib/storage"

const COLLECTION_PREFIX = "collection:"
const asOpen = (raw: unknown) => (typeof raw === "boolean" ? raw : undefined)

const GENERAL_EXAMPLES = [
  k("Bu metni daha resmi bir dille yeniden yaz"),
  k("Toplantı notlarımı maddeler hâlinde özetle"),
  k("Bir müşteriye gecikme için özür e-postası taslağı yaz"),
]

/** Genel sohbetin kurum anahtarları (GY; rota `/tenants/me/general-assistant`'dan verir) */
export interface GeneralChatCapabilities {
  code_exec: boolean
  file_upload: boolean
  documents: boolean
  /** Genel sohbetin modeli resim görüyor (GR) */
  image_input?: boolean
}

export interface ChatAssistant {
  id: string
  slug: string
  name: string
  description?: string | null
  avatar?: string | null
  /** Kod çalıştırma açık (ADR-042): eklenen dosyanın ham hâli de kısa süre saklanır */
  code_exec?: boolean
  /** Ses kanalı açık (SES S6): sohbette mikrofon düğmesi */
  voice?: boolean
  /** Açılış soruları (YT3 K7): şablonun örnek soruları, boş sohbette öneri */
  example_questions?: string[]
  /** Yayın sürümünün modeli resim görüyor (GR) */
  image_input?: boolean | null
}

/** URL değeri (`assistant`) ↔ konuşma hedefi: genel | <asistan kimliği> | collection:<kimlik>. */
export function parseTarget(value: string): ConversationTarget {
  if (value === GENERAL_VALUE) return { kind: "general" }
  if (value.startsWith(COLLECTION_PREFIX)) return { kind: "collection", id: value.slice(COLLECTION_PREFIX.length) }
  return { kind: "assistant", id: value }
}

export function valueOf(target: ConversationTarget): string {
  if (target.kind === "general") return GENERAL_VALUE
  return target.kind === "collection" ? `${COLLECTION_PREFIX}${target.id}` : target.id
}

/**
 * Sohbet ekranı (ADR-037, GSA): boşta ortada karşılama ve yazma alanı, ilk iletiden sonra yazma alanı altta; "kiminle"
 * seçimi yazma alanının alt çubuğunda. Geçmiş paneli varsayılan kapalı, düğmeyle açılır; açık / kapalı durumu sekmede
 * hatırlanır (K1); mobilde çekmece. Durum URL'de (`assistant`, `conversation`): paylaşılabilir, geri tuşu çalışır.
 * Asistan listesi ve kurum ayarı çağırandan (rota).
 */
export function ChatHome({
  value,
  conversationId,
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
  onNavigate: (next: { assistant: string; conversation?: string }) => void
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
  const remove = useDeleteConversation()
  const removeAll = useDeleteAllConversations()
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
  const target = parseTarget(value)
  const openConversation = (c: Conversation) => {
    onNavigate({ assistant: valueOf(targetOf(c)), conversation: c.id })
    setDrawerOpen(false)
  }
  const startNew = () => onNavigate({ assistant: value })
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

  const [query, setQuery] = useSessionState(STORAGE_KEYS.chatHistorySearch, "", asString)
  const words = fold(query).split(/\s+/).filter(Boolean)
  const shown = words.length
    ? history.data?.filter((c) => {
        const hay = fold(`${c.title} ${c.target_name ?? ""}`)
        return words.every((w) => hay.includes(w))
      })
    : history.data
  const list =
    words.length && shown?.length === 0 ? (
      <p className="px-2 py-4 text-label text-muted-foreground">
        {t("“{{query}}” ile eşleşen sohbet yok.", { query: query.trim() })}
      </p>
    ) : (
      <ConversationList
        conversations={shown}
        loading={history.isPending}
        error={history.error}
        onRetry={() => void history.refetch()}
        activeId={conversationId}
        onOpen={openConversation}
        onDelete={(id) => remove.mutateAsync(id).then(() => id === conversationId && startNew())}
        onDeleteAll={() => removeAll.mutateAsync().then(startNew)}
      />
    )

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
      history={list}
      search={(history.data?.length ?? 0) > 0 ? { value: query, onChange: setQuery } : undefined}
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
  const title = (conversationId && history.data?.find((c) => c.id === conversationId)?.title) || t("Yeni sohbet")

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
          <p className="min-w-0 flex-1 truncate text-card-title font-semibold">{title}</p>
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
          <TargetChat
            key={value}
            target={target}
            conversationId={conversationId}
            onActive={(id) => onNavigate({ assistant: value, conversation: id })}
            onNew={startNew}
            intro={introOf(t, target, assistants, general?.documents ?? false)}
            examples={
              target.kind === "general" ? GENERAL_EXAMPLES.map((e) => t(e)) : (current?.example_questions ?? [])
            }
            notice={target.kind === "general" ? generalVoiceNotice : notice}
            attachmentMax={attachmentMax}
            // Genel hedefte ek ve ham dosya kurum anahtarından: dosya ekleme kapalıysa ek düğmesi yok (GY kabul 1)
            attach={target.kind !== "general" || !!general?.file_upload}
            rawUpload={target.kind === "general" ? !!(general?.code_exec && general.file_upload) : !!current?.code_exec}
            images={chatImages(target.kind === "general" ? general?.image_input : current?.image_input, imageInput)}
            speaker={{ name: speakerName, avatar: speakerAvatar("sm") }}
            welcome={<h2 className="text-2xl font-semibold md:text-display">{t("Merhaba, bugün ne yapalım?")}</h2>}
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
            voice={voice}
            dictation={dictation}
          />
        </div>
      </section>
    </div>
  )
}
