import { useEffect, useId, useRef, useState, useEffectEvent } from "react"
import { Link } from "@tanstack/react-router"
import { RotateCcwIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { AssistantAvatar } from "@/components/shared/assistant-avatar"
import { ChatConversation, type ChatActivity } from "@/components/shared/chat/chat-conversation"
import { BudgetNotice } from "@/components/shared/chat/budget-notice"
import { ConversationBar } from "@/components/shared/chat/conversation-bar"
import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { StatusBadge } from "@/components/shared/status-badge"
import { Button } from "@/components/ui/button"
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select"
import type { ChatDecision, ChatMessageIn, ChatProgress } from "@/lib/chat/types"
import { useConversationChat, useDeleteAllConversations, useDeleteConversation } from "@/lib/chat/hooks"
import { useModelChatImages } from "@/lib/chat/images"
import { deleteAttachment, uploadAttachment } from "@/lib/chat/api"
import type { PlaygroundModel } from "@/lib/models/api"
import { asString, useSessionState } from "@/lib/session-state"
import {
  useAssistantChat,
  useAssistants,
  useCatalog,
  useVoiceSession,
} from "@/features/assistants/hooks/use-assistants"
import { useCollectionChoices } from "@/lib/collections/hooks"
import { useModelLabel } from "@/lib/models/hooks"
import { useTenantLimits } from "@/lib/tenant-limits/hooks"
import { type Assistant, type AssistantDraft, hasDefinition } from "@/features/assistants/types"
import { AssistantBadge } from "@/features/assistants/components/assistant-badge"
import { ModelSelect, TemperatureRange, CodeDialog } from "@/components/shared/playground/controls-parts"
import { PlaygroundLayout } from "@/components/shared/playground/playground-layout"
import { WorkPanel } from "@/components/shared/playground/work-panel"
import { numberFormat } from "@/lib/format"
import { STORAGE_KEYS } from "@/lib/storage"

const asNumber = (raw: unknown) => (typeof raw === "number" ? raw : undefined)
/** Koleksiyon kimlikleri: dizi ve her öğe metin değilse varsayılana düşer. */
function asStrings(raw: unknown): string[] | undefined {
  if (!Array.isArray(raw)) return undefined
  const items: unknown[] = raw
  const strings = items.filter((x): x is string => typeof x === "string")
  return strings.length === items.length ? strings : undefined
}

export function AssistantMode({
  assistantId,
  conversationId,
  canManage,
  onSelect,
  onConversation,
  chatNotice,
  attachmentMax = 3,
  voiceRetentionDays = 30,
}: {
  assistantId?: string
  /** Adresteki açık konuşma (kayıtlı ayarlarla deneme) */
  conversationId?: string
  canManage: boolean
  onSelect: (id: string) => void
  onConversation: (id: string | null) => void
  chatNotice?: string
  /** İleti başına en çok ek (kurum kısıtı, ADR-038) */
  attachmentMax?: number
  /** Sesli görüşmenin yazısının saklama süresi (kurum kısıtı, S6b) */
  voiceRetentionDays?: number
}) {
  const assistants = useAssistants()
  const { t } = useTranslation()
  if (assistants.isPending) return <LoadingSkeleton rows={4} />
  if (assistants.isError) return <ErrorState error={assistants.error} onRetry={() => assistants.refetch()} />
  // Yalnızca yayındakiler (ADR-043) ve tanımı görülebilenler (YT3 K7: deneme ayarları tanımdan)
  const list = assistants.data.filter(hasDefinition).filter((a) => a.published_version != null)
  const assistant = list.find((a) => a.id === assistantId) ?? list[0]
  if (!assistant) {
    return (
      <div className="flex flex-col gap-4">
        <EmptyState
          art="playground"
          description={t(
            "Henüz yayında bir asistanın yok. Katalogdan bir şablonla oluştur; genel asistanla Sohbet'te konuşabilirsin."
          )}
          action={
            canManage ? (
              <Button asChild>
                <Link to="/assistants/catalog">{t("Kataloğa git")}</Link>
              </Button>
            ) : undefined
          }
          secondary={
            <Button asChild variant="outline">
              <Link to="/chat">{t("Sohbete git")}</Link>
            </Button>
          }
        />
      </div>
    )
  }
  return (
    <AssistantPlayground
      key={assistant.id} // asistan değişince ayarlar ve sohbet sıfırlanır
      assistant={assistant}
      assistants={list}
      canManage={canManage}
      onSelect={onSelect}
      conversationId={assistant.id === assistantId ? conversationId : undefined}
      onConversation={onConversation}
      chatNotice={chatNotice}
      attachmentMax={attachmentMax}
      voiceRetentionDays={voiceRetentionDays}
    />
  )
}
function AssistantPlayground({
  assistant,
  assistants,
  canManage,
  onSelect,
  conversationId,
  onConversation,
  chatNotice,
  attachmentMax,
  voiceRetentionDays,
}: {
  assistant: Assistant
  assistants: Assistant[]
  canManage: boolean
  onSelect: (id: string) => void
  conversationId?: string
  onConversation: (id: string | null) => void
  chatNotice?: string
  attachmentMax: number
  voiceRetentionDays: number
}) {
  const modelLabel = useModelLabel()
  const saved = assistant.definition
  // Kaydedilmemiş deneme ayarları sekmede kalır (başka sayfaya gidip dönünce)
  const settingsKey = (name: string) =>
    `${STORAGE_KEYS.playgroundSettings}.${assistant.id}.${assistant.updated_at}.${name}`
  const [model, setModel] = useSessionState<PlaygroundModel>(settingsKey("model"), saved.model, asString)
  const [temperature, setTemperature] = useSessionState(settingsKey("temperature"), saved.temperature, asNumber)
  const [collectionIds, setCollectionIds] = useSessionState(
    settingsKey("collections"),
    assistant.collection_ids,
    asStrings
  )
  const catalog = useCatalog()
  const collections = useCollectionChoices()
  const chat = useAssistantChat()
  const voiceSession = useVoiceSession()
  const messageMax = useTenantLimits().chat_message_max_chars // ileti sınırı kurumdan (GSA Kabul 6)
  const selectId = useId()
  const [activity, setActivity] = useState<ChatActivity>({ pending: false, failed: false, steps: [], reply: null })
  const { t } = useTranslation()

  const dirty =
    model !== saved.model ||
    temperature !== saved.temperature ||
    collectionIds.length !== assistant.collection_ids.length
  const images = useModelChatImages(model) // resim eki (GR): denenen modelin görmesi ve kurum anahtarı
  const draft: AssistantDraft = { definition: { ...saved, model, temperature }, collection_ids: collectionIds }
  const target = { kind: "assistant", id: assistant.id } as const
  const conversation = useConversationChat(target, conversationId ?? null)
  const activeId = conversation.activeId
  // Adres yalnızca açık konuşma değişince yazılır: geri çağırma ve adresteki değer olayın içinde son hâliyle okunur
  const syncAddress = useEffectEvent((id: string | null) => {
    if (id !== (conversationId ?? null)) onConversation(id)
  })
  useEffect(() => syncAddress(activeId), [activeId])
  const removeConversation = useDeleteConversation()
  const removeAll = useDeleteAllConversations()
  const trying = canManage && dirty // kaydedilmemiş ayarla deneme: durumsuz, geçmişe yazılmaz (ADR-032)
  const chatKey = `${conversation.chatKey}-${trying ? "trial" : "saved"}`
  // Taslak denemesi durumsuz: bu sohbette eklenen dosyalar her turda yeniden gider (SB); sohbet değişince sıfırlanır
  const draftAttachments = useRef<string[]>([])
  useEffect(() => {
    draftAttachments.current = []
  }, [chatKey])
  const send = (
    messages: ChatMessageIn[],
    onProgress?: (p: ChatProgress) => void,
    attachmentIds: string[] = [],
    action?: ChatDecision,
    signal?: AbortSignal
  ) => {
    if (!trying)
      return conversation.send(messages[messages.length - 1].content, onProgress, attachmentIds, action, signal)
    draftAttachments.current = [...new Set([...draftAttachments.current, ...attachmentIds])]
    return chat.mutateAsync({
      id: assistant.id,
      messages,
      draft,
      onProgress,
      attachmentIds: draftAttachments.current,
      signal,
    })
  }
  const examples = catalog.data?.find((x) => x.slug === assistant.template_slug)?.example_questions ?? []
  const names = new Map((collections.data ?? []).map((c) => [c.id, c.name]))
  const reset = () => {
    setModel(saved.model)
    setTemperature(saved.temperature)
    setCollectionIds(assistant.collection_ids)
  }

  return (
    <PlaygroundLayout
      settings={
        <>
          <p className="text-xs text-muted-foreground">
            {assistant.template_name ? t("{{name}} şablonundan", { name: assistant.template_name }) : t("Özel asistan")}{" "}
            · {t("{{count}} koleksiyon", { count: assistant.collection_ids.length })}
          </p>
          {canManage ? (
            <>
              <ModelSelect id="pg-a-model" value={model} onChange={setModel} />
              <TemperatureRange id="pg-a-temp" value={temperature} onChange={setTemperature} />
              <fieldset className="flex min-w-0 flex-col gap-2">
                <legend className="mb-1.5 text-sm font-medium">{t("Aramayı daralt")}</legend>
                {assistant.collection_ids.length === 0 ? (
                  <p className="text-xs text-muted-foreground">{t("Bu asistana bağlı koleksiyon yok.")}</p>
                ) : (
                  assistant.collection_ids.map((id) => (
                    <label key={id} className="flex items-center gap-2 text-sm">
                      <input
                        type="checkbox"
                        className="size-4 accent-[var(--primary)]"
                        checked={collectionIds.includes(id)}
                        onChange={(e) =>
                          setCollectionIds((cur) => (e.target.checked ? [...cur, id] : cur.filter((c) => c !== id)))
                        }
                      />
                      <span className="truncate">{names.get(id) ?? t("Koleksiyon")}</span>
                    </label>
                  ))
                )}
              </fieldset>
              <div className="flex flex-col gap-2 border-t pt-4 text-xs text-muted-foreground">
                <div className="flex flex-wrap gap-2">
                  {dirty && (
                    <Button type="button" variant="outline" size="sm" onClick={reset}>
                      <RotateCcwIcon aria-hidden /> {t("Kayıtlı ayarlara dön")}
                    </Button>
                  )}
                  <Button asChild variant="ghost" size="sm">
                    <Link
                      to="/assistants/$assistantId"
                      params={{ assistantId: assistant.id }}
                      search={{ step: "behavior" }}
                    >
                      {t("Asistanı düzenle")}
                    </Link>
                  </Button>
                </div>
              </div>
            </>
          ) : (
            <dl className="grid grid-cols-[auto_minmax(0,1fr)] gap-x-4 gap-y-1.5 text-label">
              <dt className="text-muted-foreground">{t("Model")}</dt>
              <dd>{modelLabel(saved.model)}</dd>
              <dt className="text-muted-foreground">{t("Yaratıcılık (temperature)")}</dt>
              <dd className="tabular-nums">
                {numberFormat({ minimumFractionDigits: 1, maximumFractionDigits: 1 }).format(saved.temperature)}
              </dd>
            </dl>
          )}
        </>
      }
      picker={
        <>
          <label htmlFor={selectId} className="sr-only">
            {t("Asistan")}
          </label>
          <NativeSelect id={selectId} value={assistant.id} onChange={(e) => onSelect(e.target.value)}>
            {assistants.map((a) => (
              <NativeSelectOption key={a.id} value={a.id}>
                {a.name}
              </NativeSelectOption>
            ))}
          </NativeSelect>
        </>
      }
      panel={<WorkPanel activity={activity} />}
      art={
        <AssistantAvatar
          avatar={assistant.avatar}
          seed={assistant.slug}
          name={assistant.name}
          assistantId={assistant.id}
          size="md"
        />
      }
      badges={
        <>
          <AssistantBadge verified={assistant.verified} />
          {canManage && dirty && <StatusBadge tone="warning">{t("Kaydedilmemiş ayar")}</StatusBadge>}
        </>
      }
      code={
        <CodeDialog
          target={{ kind: "assistant", modelName: assistant.model_name }}
          note={
            dirty
              ? t("API kayıtlı ayarlarla çalışır. Buradaki değişiklikleri kalıcı yapmak için asistanı düzenle.")
              : t("Yanıttaki metadata.sources, cevaptaki [1], [2] atıflarının dosya, bölüm ve sayfasıdır.")
          }
        />
      }
    >
      <ConversationBar
        conversations={conversation.list.data}
        loading={conversation.list.isPending}
        error={conversation.list.error}
        onRetry={() => void conversation.list.refetch()}
        activeId={trying ? null : conversation.activeId}
        onOpen={conversation.open}
        onNew={conversation.startNew}
        onDelete={(id) => removeConversation.mutateAsync(id).then(() => conversation.forget(id))}
        onDeleteAll={() => removeAll.mutateAsync().then(() => conversation.forget(null))}
        note={trying ? t("Kaydedilmemiş ayarlarla deneme: bu sohbet geçmişe yazılmaz.") : undefined}
      />
      {conversation.initialTurns === undefined ? (
        conversation.detail.isError ? (
          <ErrorState error={conversation.detail.error} onRetry={() => void conversation.detail.refetch()} />
        ) : (
          <LoadingSkeleton rows={3} />
        )
      ) : (
        <ChatConversation
          key={chatKey}
          composerNotice={(pending) => <BudgetNotice pending={pending} />}
          surface="card"
          maxChars={messageMax}
          runKey={trying ? `playground.${assistant.id}.trial` : `playground.${assistant.id}.${activeId ?? "new"}`}
          keepTurns={trying}
          onConversation={conversation.open}
          speaker={{
            name: assistant.name,
            avatar: (
              <AssistantAvatar
                avatar={assistant.avatar}
                seed={assistant.slug}
                name={assistant.name}
                assistantId={assistant.id}
                size="sm"
              />
            ),
          }}
          initialTurns={trying ? [] : conversation.initialTurns}
          approvals={!trying}
          onNewChat={conversation.startNew}
          notice={!trying && chatNotice ? [chatNotice] : undefined}
          feedback={
            trying
              ? undefined
              : { canShare: true, give: conversation.giveFeedback, withdraw: conversation.withdrawFeedback }
          }
          label={t("Asistanı dene")}
          attachments={{
            upload: (file) => uploadAttachment(file, !!saved.code_exec),
            remove: deleteAttachment,
            max: attachmentMax,
            images,
          }}
          send={send}
          voice={
            saved.voice
              ? {
                  start: () => voiceSession.mutateAsync({ assistantId: assistant.id }),
                  orb: (
                    <AssistantAvatar
                      avatar={assistant.avatar}
                      seed={assistant.slug}
                      name={assistant.name}
                      assistantId={assistant.id}
                      size="xl"
                    />
                  ),
                  note: trying
                    ? t(
                        "Sesli görüşme yayındaki sürümle yapılır: kaydedilmemiş ayarlar sese yansımaz. Görüşme bu sohbete yazılmaz; yazısı denetim için {{days}} gün saklanır, ses saklanmaz.",
                        { days: voiceRetentionDays }
                      )
                    : t(
                        "Sesli görüşme yayındaki sürümle yapılır ve bu sohbete yazılmaz; yazısı denetim için {{days}} gün saklanır, ses saklanmaz.",
                        { days: voiceRetentionDays }
                      ),
                }
              : undefined
          }
          showMeta
          onActivity={setActivity}
          examples={examples}
          intro={t("Bir soru sor; asistan bağlı koleksiyonlarda arar ve kaynak numarasıyla cevap verir.")}
        />
      )}
    </PlaygroundLayout>
  )
}
