import { useId, useState, type ReactNode } from "react"
import { Link } from "@tanstack/react-router"
import { BotIcon, Code2Icon, CpuIcon, RotateCcwIcon, SlidersHorizontalIcon } from "lucide-react"
import { Trans, useTranslation } from "react-i18next"
import { AssistantAvatar } from "@/components/shared/assistant-avatar"
import { cn } from "cn"

import { ChatConversation } from "@/components/shared/chat/chat-conversation"
import { ConversationBar } from "@/components/shared/chat/conversation-bar"
import { CodeBlock } from "@/components/shared/code-block"
import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { FormField } from "@/components/shared/form-field"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { StatusBadge } from "@/components/shared/status-badge"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog"
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { Textarea } from "@/components/ui/textarea"
import type { ChatDecision, ChatMessageIn, ChatProgress } from "@/lib/chat/types"
import { PUBLIC_API_URL } from "@/lib/config"
import { formatNumber } from "@/lib/format"
import { k } from "@/lib/i18n"
import { useConversationChat, useDeleteAllConversations, useDeleteConversation } from "@/lib/chat/hooks"
import type { PlaygroundModel } from "../api"
import {
  useAssistantChat,
  useAssistants,
  useCatalog,
  useCollectionChoices,
  usePlaygroundChat,
} from "../hooks/use-assistants"
import { playgroundSnippets, type SnippetTarget } from "../playground-snippets"
import { useAvailableModels, useModelLabel } from "@/lib/models/hooks"
import type { Assistant, AssistantDraft } from "../types"
import { AssistantBadge } from "./assistant-badge"

export type PlaygroundMode = "asistan" | "model"

const MODEL_EXAMPLES = [
  k("Bir müşteri şikâyetine nazik bir yanıt taslağı yaz."),
  k("KVKK'yı iki cümleyle anlat."),
  k("Toplantı notlarını üç maddede özetlemek için bir şablon öner."),
] as const

/**
 * Playground (docs/10, 1.10.5): solda ayarlar, sağda sohbet, "Kodu al". Asistan modunda yönetici model,
 * yaratıcılık ve bilgi tabanını kaydetmeden değiştirebilir (taslak); model modunda düz model, dokümansız.
 */
export function Playground({
  mode,
  assistantId,
  canManage,
  onChange,
  chatNotice,
}: {
  mode: PlaygroundMode
  assistantId?: string
  canManage: boolean
  onChange: (next: { mod: PlaygroundMode; asistan?: string }) => void
  /** Asistan sohbeti saklanıyor ve kurum soru konularını açtıysa çalışana not (ADR-033) */
  chatNotice?: string
}) {
  const switcher = <ModeSwitch mode={mode} onChange={(mod) => onChange({ mod, asistan: assistantId })} />
  if (mode === "model") return <ModelPlayground switcher={switcher} />
  return (
    <AssistantMode
      assistantId={assistantId}
      canManage={canManage}
      switcher={switcher}
      onChange={onChange}
      chatNotice={chatNotice}
    />
  )
}

function AssistantMode({
  assistantId,
  canManage,
  switcher,
  onChange,
  chatNotice,
}: {
  assistantId?: string
  canManage: boolean
  switcher: ReactNode
  onChange: (next: { mod: PlaygroundMode; asistan?: string }) => void
  chatNotice?: string
}) {
  const assistants = useAssistants()
  const { t } = useTranslation()
  if (assistants.isPending) return <LoadingSkeleton rows={4} />
  if (assistants.isError) return <ErrorState error={assistants.error} onRetry={() => assistants.refetch()} />
  const list = assistants.data.filter((a) => a.published_version != null) // yalnızca yayındakiler (ADR-043)
  const assistant = list.find((a) => a.id === assistantId) ?? list[0]
  if (!assistant) {
    return (
      <div className="flex flex-col gap-4">
        <div className="max-w-xs">{switcher}</div>
        <EmptyState
          description={t("Henüz bir asistanın yok. Katalogdan bir şablonla oluştur ya da düz modeli dene.")}
          action={
            canManage ? (
              <Button asChild>
                <Link to="/asistanlar/katalog">{t("Kataloğa git")}</Link>
              </Button>
            ) : undefined
          }
          secondary={
            <Button variant="outline" onClick={() => onChange({ mod: "model" })}>
              {t("Düz modeli dene")}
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
      switcher={switcher}
      onSelect={(id) => onChange({ mod: "asistan", asistan: id })}
      chatNotice={chatNotice}
    />
  )
}

function AssistantPlayground({
  assistant,
  assistants,
  canManage,
  switcher,
  onSelect,
  chatNotice,
}: {
  assistant: Assistant
  assistants: Assistant[]
  canManage: boolean
  switcher: ReactNode
  onSelect: (id: string) => void
  chatNotice?: string
}) {
  const modelLabel = useModelLabel()
  const saved = assistant.definition
  const [model, setModel] = useState<PlaygroundModel>(saved.model)
  const [temperature, setTemperature] = useState(saved.temperature)
  const [collectionIds, setCollectionIds] = useState<string[]>(assistant.collection_ids)
  const catalog = useCatalog()
  const collections = useCollectionChoices()
  const chat = useAssistantChat()
  const selectId = useId()
  const { t } = useTranslation()

  const dirty =
    model !== saved.model ||
    temperature !== saved.temperature ||
    collectionIds.length !== assistant.collection_ids.length
  const draft: AssistantDraft = { definition: { ...saved, model, temperature }, collection_ids: collectionIds }
  const target = { kind: "assistant", id: assistant.id } as const
  const conversation = useConversationChat(target)
  const removeConversation = useDeleteConversation()
  const removeAll = useDeleteAllConversations()
  const trying = canManage && dirty // kaydedilmemiş ayarla deneme: durumsuz, geçmişe yazılmaz (ADR-032)
  const send = (
    messages: ChatMessageIn[],
    onProgress?: (p: ChatProgress) => void,
    _attachmentIds?: string[],
    action?: ChatDecision
  ) =>
    trying
      ? chat.mutateAsync({ id: assistant.id, messages, draft, onProgress })
      : conversation.send(messages[messages.length - 1].content, onProgress, [], action)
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
          {switcher}
          <div className="flex flex-col gap-1.5">
            <label htmlFor={selectId} className="text-sm font-medium">
              {t("Asistan")}
            </label>
            <NativeSelect id={selectId} value={assistant.id} onChange={(e) => onSelect(e.target.value)}>
              {assistants.map((a) => (
                <NativeSelectOption key={a.id} value={a.id}>
                  {a.name}
                </NativeSelectOption>
              ))}
            </NativeSelect>
            <p className="text-xs text-muted-foreground">
              {assistant.template_name
                ? t("{{name}} şablonundan", { name: assistant.template_name })
                : t("Özel asistan")}{" "}
              · {t("{{count}} koleksiyon", { count: assistant.collection_ids.length })}
            </p>
          </div>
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
                <p>{t("Buradaki değişiklikler kaydedilmez; yalnızca bu denemede geçerli.")}</p>
                <div className="flex flex-wrap gap-2">
                  {dirty && (
                    <Button type="button" variant="outline" size="sm" onClick={reset}>
                      <RotateCcwIcon aria-hidden /> {t("Kayıtlı ayarlara dön")}
                    </Button>
                  )}
                  <Button asChild variant="ghost" size="sm">
                    <Link
                      to="/asistanlar/$assistantId"
                      params={{ assistantId: assistant.id }}
                      search={{ adim: "davranis" }}
                    >
                      {t("Asistanı düzenle")}
                    </Link>
                  </Button>
                </div>
              </div>
            </>
          ) : (
            <dl className="grid grid-cols-[auto_minmax(0,1fr)] gap-x-4 gap-y-1.5 text-[13px]">
              <dt className="text-muted-foreground">{t("Model")}</dt>
              <dd>{modelLabel(saved.model)}</dd>
              <dt className="text-muted-foreground">{t("Yaratıcılık")}</dt>
              <dd className="tabular-nums">{saved.temperature.toFixed(1)}</dd>
            </dl>
          )}
        </>
      }
      title={assistant.name}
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
          key={`${conversation.chatKey}-${trying ? "deneme" : "kayit"}`}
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
          notice={trying ? undefined : chatNotice}
          feedback={
            trying
              ? undefined
              : { canShare: true, give: conversation.giveFeedback, withdraw: conversation.withdrawFeedback }
          }
          label={t("Asistanı dene")}
          send={send}
          showMeta
          examples={examples}
          intro={t("Bir soru sor; asistan bağlı koleksiyonlarda arar ve kaynak numarasıyla cevap verir.")}
        />
      )}
    </PlaygroundLayout>
  )
}

function ModelPlayground({ switcher }: { switcher: ReactNode }) {
  const modelLabel = useModelLabel()
  const [model, setModel] = useState<PlaygroundModel>("strong")
  const [temperature, setTemperature] = useState(0.7)
  const [system, setSystem] = useState("")
  const chat = usePlaygroundChat()
  const { t } = useTranslation()
  const send = (messages: ChatMessageIn[], onProgress?: (p: ChatProgress) => void) =>
    chat.mutateAsync({ model, temperature, messages, onProgress, ...(system.trim() ? { system_prompt: system } : {}) })
  return (
    <PlaygroundLayout
      settings={
        <>
          {switcher}
          <ModelSelect id="pg-m-model" value={model} onChange={setModel} />
          <TemperatureRange id="pg-m-temp" value={temperature} onChange={setTemperature} />
          <FormField
            id="pg-m-system"
            label={t("Talimat (isteğe bağlı)")}
            help={t("Sistem iletisi: modelin rolünü ve üslubunu belirler.")}
          >
            {(aria) => (
              <Textarea
                id="pg-m-system"
                {...aria}
                rows={5}
                maxLength={8000}
                value={system}
                onChange={(e) => setSystem(e.target.value)}
                placeholder={t("Örn. Sen kurumun müşteri hizmetleri asistanısın; kısa ve nazik yaz.")}
              />
            )}
          </FormField>
          <p className="border-t pt-4 text-xs text-muted-foreground">
            {t("Düz model dokümanlarına erişmez. Dokümanlara dayalı cevap için asistan seç.")}
          </p>
        </>
      }
      title={modelLabel(model)}
      art={
        <span className="flex size-10 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary">
          <CpuIcon aria-hidden className="size-5" />
        </span>
      }
      badges={<StatusBadge tone="neutral">{t("Dokümansız")}</StatusBadge>}
      code={<CodeDialog target={{ kind: "model", model: modelLabel(model), temperature, systemPrompt: system }} />}
    >
      <ChatConversation
        label={t("Modeli dene")}
        send={send}
        showMeta
        pendingLabel={t("Model yazıyor…")}
        examples={MODEL_EXAMPLES.map((e) => t(e))}
        intro={t("Modelle doğrudan konuş. Talimat ve yaratıcılık ayarları bir sonraki iletiden itibaren geçerli.")}
      />
    </PlaygroundLayout>
  )
}

function PlaygroundLayout({
  settings,
  title,
  art,
  badges,
  code,
  children,
}: {
  settings: ReactNode
  title: string
  art: ReactNode
  badges: ReactNode
  code: ReactNode
  children: ReactNode
}) {
  const { t } = useTranslation()
  return (
    <div className="grid grid-cols-[minmax(0,1fr)] gap-6 lg:grid-cols-[320px_minmax(0,1fr)]">
      <aside
        aria-label={t("Ayarlar")}
        className="flex min-w-0 flex-col gap-5 self-start rounded-xl border bg-card p-5 shadow-xs lg:sticky lg:top-20"
      >
        <h2 className="flex items-center gap-2 text-[15px] font-semibold">
          <SlidersHorizontalIcon aria-hidden className="size-4 text-muted-foreground" /> {t("Ayarlar")}
        </h2>
        {settings}
      </aside>
      <section
        aria-label={t("Sohbet")}
        className="flex min-w-0 flex-col gap-5 rounded-xl border bg-card p-5 shadow-xs sm:p-6"
      >
        <div className="flex flex-wrap items-center gap-3">
          {art}
          <div className="flex min-w-0 flex-1 flex-col gap-1">
            <h2 className="truncate text-base font-semibold">{title}</h2>
            <div className="flex flex-wrap items-center gap-1.5">{badges}</div>
          </div>
          {code}
        </div>
        {children}
      </section>
    </div>
  )
}

function ModeSwitch({ mode, onChange }: { mode: PlaygroundMode; onChange: (m: PlaygroundMode) => void }) {
  const { t } = useTranslation()
  const items = [
    { value: "asistan", label: t("Asistan"), icon: BotIcon },
    { value: "model", label: t("Düz model"), icon: CpuIcon },
  ] as const
  return (
    <div role="group" aria-label={t("Deneme türü")} className="grid grid-cols-2 gap-1 rounded-lg bg-secondary p-1">
      {items.map((i) => (
        <button
          key={i.value}
          type="button"
          aria-pressed={mode === i.value}
          onClick={() => onChange(i.value)}
          className={cn(
            "flex h-9 items-center justify-center gap-1.5 rounded-md text-sm transition-[background-color,color,box-shadow] duration-150 outline-none focus-visible:ring-3 focus-visible:ring-ring/50",
            mode === i.value
              ? "bg-card font-medium text-foreground shadow-xs"
              : "text-muted-foreground hover:text-foreground"
          )}
        >
          <i.icon aria-hidden className="size-4" />
          {i.label}
        </button>
      ))}
    </div>
  )
}

function ModelSelect({
  id,
  value,
  onChange,
}: {
  id: string
  value: PlaygroundModel
  onChange: (m: PlaygroundModel) => void
}) {
  const { t } = useTranslation()
  const models = useAvailableModels()
  const current = models.find((m) => m.role === value)
  const help = current && t("Bağlam: {{value}} token", { value: formatNumber(current.context) })
  return (
    <FormField id={id} label={t("Model")} help={help}>
      {(aria) => (
        <NativeSelect id={id} {...aria} value={value} onChange={(e) => onChange(e.target.value as PlaygroundModel)}>
          {(models.length ? models : [{ role: value, name: value }]).map((m) => (
            <NativeSelectOption key={m.role} value={m.role}>
              {m.name}
            </NativeSelectOption>
          ))}
        </NativeSelect>
      )}
    </FormField>
  )
}

function TemperatureRange({ id, value, onChange }: { id: string; value: number; onChange: (v: number) => void }) {
  const { t } = useTranslation()
  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={id} className="flex items-center justify-between text-sm font-medium">
        {t("Yaratıcılık")}
        <span className="font-mono text-xs text-muted-foreground tabular-nums">{value.toFixed(1)}</span>
      </label>
      <input
        id={id}
        type="range"
        min={0}
        max={1}
        step={0.1}
        value={value}
        onChange={(e) => onChange(Number(e.target.value))}
        className="w-full accent-[var(--primary)]"
      />
      <div className="flex justify-between text-xs text-muted-foreground">
        <span>{t("Tutarlı")}</span>
        <span>{t("Yaratıcı")}</span>
      </div>
    </div>
  )
}

function CodeDialog({ target, note }: { target: SnippetTarget; note?: string }) {
  const snippets = playgroundSnippets(PUBLIC_API_URL, target)
  const { t } = useTranslation()
  return (
    <Dialog>
      <DialogTrigger asChild>
        <Button variant="outline">
          <Code2Icon aria-hidden /> {t("Kodu al")}
        </Button>
      </DialogTrigger>
      <DialogContent className="max-h-[90svh] overflow-y-auto sm:max-w-2xl">
        <DialogHeader>
          <DialogTitle>{t("Uygulamandan çağır")}</DialogTitle>
          <DialogDescription>
            <Trans
              i18nKey="OpenAI uyumlu API; anahtarını <link>API anahtarları</link> sayfasından oluştur ve <code>HISAR_API_KEY</code> ortam değişkenine koy."
              components={{
                link: <Link to="/anahtarlar" className="text-primary underline-offset-2 hover:underline" />,
                code: <span className="font-mono" />,
              }}
            />
          </DialogDescription>
        </DialogHeader>
        <Tabs defaultValue="curl" className="min-w-0">
          <TabsList>
            <TabsTrigger value="curl">curl</TabsTrigger>
            <TabsTrigger value="python">Python</TabsTrigger>
            <TabsTrigger value="typescript">TypeScript</TabsTrigger>
          </TabsList>
          <TabsContent value="curl" className="min-w-0">
            <CodeBlock code={snippets.curl} label={t("Terminal")} />
          </TabsContent>
          <TabsContent value="python" className="min-w-0">
            <CodeBlock code={snippets.python} label="Python" />
          </TabsContent>
          <TabsContent value="typescript" className="min-w-0">
            <CodeBlock code={snippets.typescript} label="TypeScript" />
          </TabsContent>
        </Tabs>
        {note && <p className="text-xs text-muted-foreground">{note}</p>}
        <p className="text-xs text-muted-foreground">
          {t(
            "İK, ERP gibi uygulamalara iframe ya da SDK ile gömmek için asistan sayfasının son adımındaki “Uygulamana göm” bölümünü kullan."
          )}
        </p>
      </DialogContent>
    </Dialog>
  )
}
