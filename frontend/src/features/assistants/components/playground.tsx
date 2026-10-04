import { useId, useState, type ReactNode } from "react"
import { Link } from "@tanstack/react-router"
import { BotIcon, Code2Icon, CpuIcon, RotateCcwIcon, SlidersHorizontalIcon } from "lucide-react"
import { cn } from "cn"

import { ChatConversation } from "@/components/shared/chat-conversation"
import { CodeBlock } from "@/components/shared/code-block"
import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { FormField } from "@/components/shared/form-field"
import { GeneratedArt } from "@/components/shared/generated-art"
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
import type { ChatMessageIn, ChatProgress } from "@/lib/chat"
import { PUBLIC_API_URL } from "@/lib/config"
import type { PlaygroundModel } from "../api"
import {
  useAssistantChat,
  useAssistants,
  useCatalog,
  useCollectionChoices,
  usePlaygroundChat,
} from "../hooks/use-assistants"
import { playgroundSnippets, type SnippetTarget } from "../playground-snippets"
import { MODELS } from "../tools"
import type { Assistant, AssistantDraft } from "../types"
import { AssistantBadge } from "./assistant-badge"

export type PlaygroundMode = "asistan" | "model"

const MODEL_EXAMPLES = [
  "Bir müşteri şikâyetine nazik bir yanıt taslağı yaz.",
  "KVKK'yı iki cümleyle anlat.",
  "Toplantı notlarını üç maddede özetlemek için bir şablon öner.",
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
}: {
  mode: PlaygroundMode
  assistantId?: string
  canManage: boolean
  onChange: (next: { mod: PlaygroundMode; asistan?: string }) => void
}) {
  const switcher = <ModeSwitch mode={mode} onChange={(mod) => onChange({ mod, asistan: assistantId })} />
  if (mode === "model") return <ModelPlayground switcher={switcher} />
  return <AssistantMode assistantId={assistantId} canManage={canManage} switcher={switcher} onChange={onChange} />
}

function AssistantMode({
  assistantId,
  canManage,
  switcher,
  onChange,
}: {
  assistantId?: string
  canManage: boolean
  switcher: ReactNode
  onChange: (next: { mod: PlaygroundMode; asistan?: string }) => void
}) {
  const assistants = useAssistants()
  if (assistants.isPending) return <LoadingSkeleton rows={4} />
  if (assistants.isError) return <ErrorState error={assistants.error} onRetry={() => assistants.refetch()} />
  const list = assistants.data
  const assistant = list.find((a) => a.id === assistantId) ?? list[0]
  if (!assistant) {
    return (
      <div className="flex flex-col gap-4">
        <div className="max-w-xs">{switcher}</div>
        <EmptyState
          description="Henüz bir asistanın yok. Katalogdan bir şablonla oluştur ya da düz modeli dene."
          action={
            canManage ? (
              <Button asChild>
                <Link to="/asistanlar/katalog">Kataloğa git</Link>
              </Button>
            ) : undefined
          }
          secondary={
            <Button variant="outline" onClick={() => onChange({ mod: "model" })}>
              Düz modeli dene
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
    />
  )
}

function AssistantPlayground({
  assistant,
  assistants,
  canManage,
  switcher,
  onSelect,
}: {
  assistant: Assistant
  assistants: Assistant[]
  canManage: boolean
  switcher: ReactNode
  onSelect: (id: string) => void
}) {
  const saved = assistant.definition
  const [model, setModel] = useState<PlaygroundModel>(saved.model)
  const [temperature, setTemperature] = useState(saved.temperature)
  const [collectionIds, setCollectionIds] = useState<string[]>(assistant.collection_ids)
  const catalog = useCatalog()
  const collections = useCollectionChoices()
  const chat = useAssistantChat()
  const selectId = useId()

  const dirty =
    model !== saved.model ||
    temperature !== saved.temperature ||
    collectionIds.length !== assistant.collection_ids.length
  const draft: AssistantDraft = { definition: { ...saved, model, temperature }, collection_ids: collectionIds }
  const send = (messages: ChatMessageIn[], onProgress?: (p: ChatProgress) => void) =>
    chat.mutateAsync({ id: assistant.id, messages, draft: canManage && dirty ? draft : undefined, onProgress })
  const examples = catalog.data?.find((t) => t.slug === assistant.template_slug)?.example_questions ?? []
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
              Asistan
            </label>
            <NativeSelect id={selectId} value={assistant.id} onChange={(e) => onSelect(e.target.value)}>
              {assistants.map((a) => (
                <NativeSelectOption key={a.id} value={a.id}>
                  {a.name}
                </NativeSelectOption>
              ))}
            </NativeSelect>
            <p className="text-xs text-muted-foreground">
              {assistant.template_name ? `${assistant.template_name} şablonundan` : "Özel asistan"} ·{" "}
              {assistant.collection_ids.length} koleksiyon
            </p>
          </div>
          {canManage ? (
            <>
              <ModelSelect id="pg-a-model" value={model} onChange={setModel} />
              <TemperatureRange id="pg-a-temp" value={temperature} onChange={setTemperature} />
              <fieldset className="flex min-w-0 flex-col gap-2">
                <legend className="mb-1.5 text-sm font-medium">Aramayı daralt</legend>
                {assistant.collection_ids.length === 0 ? (
                  <p className="text-xs text-muted-foreground">Bu asistana bağlı koleksiyon yok.</p>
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
                      <span className="truncate">{names.get(id) ?? "Koleksiyon"}</span>
                    </label>
                  ))
                )}
              </fieldset>
              <div className="flex flex-col gap-2 border-t pt-4 text-xs text-muted-foreground">
                <p>Buradaki değişiklikler kaydedilmez; yalnızca bu denemede geçerli.</p>
                <div className="flex flex-wrap gap-2">
                  {dirty && (
                    <Button type="button" variant="outline" size="sm" onClick={reset}>
                      <RotateCcwIcon aria-hidden /> Kayıtlı ayarlara dön
                    </Button>
                  )}
                  <Button asChild variant="ghost" size="sm">
                    <Link
                      to="/asistanlar/$assistantId"
                      params={{ assistantId: assistant.id }}
                      search={{ adim: "davranis" }}
                    >
                      Asistanı düzenle
                    </Link>
                  </Button>
                </div>
              </div>
            </>
          ) : (
            <dl className="grid grid-cols-[auto_minmax(0,1fr)] gap-x-4 gap-y-1.5 text-[13px]">
              <dt className="text-muted-foreground">Model</dt>
              <dd>{MODELS.find((m) => m.value === saved.model)?.label ?? saved.model}</dd>
              <dt className="text-muted-foreground">Yaratıcılık</dt>
              <dd className="tabular-nums">{saved.temperature.toFixed(1)}</dd>
            </dl>
          )}
        </>
      }
      title={assistant.name}
      art={
        <span className="size-10 shrink-0 overflow-hidden rounded-lg">
          <GeneratedArt seed={assistant.id} className="size-full" />
        </span>
      }
      badges={
        <>
          <AssistantBadge verified={assistant.verified} />
          {canManage && dirty && <StatusBadge tone="warning">Kaydedilmemiş ayar</StatusBadge>}
        </>
      }
      code={
        <CodeDialog
          target={{ kind: "assistant", modelName: assistant.model_name }}
          note={
            dirty
              ? "API kayıtlı ayarlarla çalışır. Buradaki değişiklikleri kalıcı yapmak için asistanı düzenle."
              : "Yanıttaki metadata.sources, cevaptaki [1], [2] atıflarının dosya, bölüm ve sayfasıdır."
          }
        />
      }
    >
      <ChatConversation
        label="Asistanı dene"
        send={send}
        showMeta
        examples={examples}
        intro="Bir soru sor; asistan bağlı koleksiyonlarda arar ve kaynak numarasıyla cevap verir."
      />
    </PlaygroundLayout>
  )
}

function ModelPlayground({ switcher }: { switcher: ReactNode }) {
  const [model, setModel] = useState<PlaygroundModel>("strong")
  const [temperature, setTemperature] = useState(0.7)
  const [system, setSystem] = useState("")
  const chat = usePlaygroundChat()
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
            label="Talimat (isteğe bağlı)"
            help="Sistem iletisi: modelin rolünü ve üslubunu belirler."
          >
            {(aria) => (
              <Textarea
                id="pg-m-system"
                {...aria}
                rows={5}
                maxLength={8000}
                value={system}
                onChange={(e) => setSystem(e.target.value)}
                placeholder="Örn. Sen kurumun müşteri hizmetleri asistanısın; kısa ve nazik yaz."
              />
            )}
          </FormField>
          <p className="border-t pt-4 text-xs text-muted-foreground">
            Düz model dokümanlarına erişmez. Dokümanlara dayalı cevap için asistan seç.
          </p>
        </>
      }
      title={MODELS.find((m) => m.value === model)?.label ?? model}
      art={
        <span className="flex size-10 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary">
          <CpuIcon aria-hidden className="size-5" />
        </span>
      }
      badges={<StatusBadge tone="neutral">Dokümansız</StatusBadge>}
      code={<CodeDialog target={{ kind: "model", model, temperature, systemPrompt: system }} />}
    >
      <ChatConversation
        label="Modeli dene"
        send={send}
        showMeta
        pendingLabel="Model yazıyor…"
        examples={MODEL_EXAMPLES}
        intro="Modelle doğrudan konuş. Talimat ve yaratıcılık ayarları bir sonraki iletiden itibaren geçerli."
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
  return (
    <div className="grid grid-cols-[minmax(0,1fr)] gap-6 lg:grid-cols-[320px_minmax(0,1fr)]">
      <aside
        aria-label="Ayarlar"
        className="flex min-w-0 flex-col gap-5 self-start rounded-xl border bg-card p-5 shadow-xs lg:sticky lg:top-20"
      >
        <h2 className="flex items-center gap-2 text-[15px] font-semibold">
          <SlidersHorizontalIcon aria-hidden className="size-4 text-muted-foreground" /> Ayarlar
        </h2>
        {settings}
      </aside>
      <section
        aria-label="Sohbet"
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
  const items = [
    { value: "asistan", label: "Asistan", icon: BotIcon },
    { value: "model", label: "Düz model", icon: CpuIcon },
  ] as const
  return (
    <div role="group" aria-label="Deneme türü" className="grid grid-cols-2 gap-1 rounded-lg bg-secondary p-1">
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
  return (
    <FormField id={id} label="Model" help={MODELS.find((m) => m.value === value)?.help}>
      {(aria) => (
        <NativeSelect id={id} {...aria} value={value} onChange={(e) => onChange(e.target.value as PlaygroundModel)}>
          {MODELS.map((m) => (
            <NativeSelectOption key={m.value} value={m.value}>
              {m.label}
            </NativeSelectOption>
          ))}
        </NativeSelect>
      )}
    </FormField>
  )
}

function TemperatureRange({ id, value, onChange }: { id: string; value: number; onChange: (v: number) => void }) {
  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={id} className="flex items-center justify-between text-sm font-medium">
        Yaratıcılık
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
        <span>Tutarlı</span>
        <span>Yaratıcı</span>
      </div>
    </div>
  )
}

function CodeDialog({ target, note }: { target: SnippetTarget; note?: string }) {
  const snippets = playgroundSnippets(PUBLIC_API_URL, target)
  return (
    <Dialog>
      <DialogTrigger asChild>
        <Button variant="outline">
          <Code2Icon aria-hidden /> Kodu al
        </Button>
      </DialogTrigger>
      <DialogContent className="max-h-[90svh] overflow-y-auto sm:max-w-2xl">
        <DialogHeader>
          <DialogTitle>Uygulamandan çağır</DialogTitle>
          <DialogDescription>
            OpenAI uyumlu API; anahtarını{" "}
            <Link to="/anahtarlar" className="text-primary underline-offset-2 hover:underline">
              API anahtarları
            </Link>{" "}
            sayfasından oluştur ve <span className="font-mono">HISAR_API_KEY</span> ortam değişkenine koy.
          </DialogDescription>
        </DialogHeader>
        <Tabs defaultValue="curl" className="min-w-0">
          <TabsList>
            <TabsTrigger value="curl">curl</TabsTrigger>
            <TabsTrigger value="python">Python</TabsTrigger>
            <TabsTrigger value="typescript">TypeScript</TabsTrigger>
          </TabsList>
          <TabsContent value="curl" className="min-w-0">
            <CodeBlock code={snippets.curl} label="Terminal" />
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
          İK, ERP gibi uygulamalara iframe ya da SDK ile gömmek için asistan sayfasının son adımındaki "Uygulamana göm"
          bölümünü kullan.
        </p>
      </DialogContent>
    </Dialog>
  )
}
