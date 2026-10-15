import {
  Fragment,
  useEffect,
  useId,
  useRef,
  useState,
  type ChangeEvent,
  type DragEvent,
  type FormEvent,
  type KeyboardEvent,
  type ReactNode,
} from "react"
import { DownloadIcon, PaperclipIcon, SendIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { ActionApproval } from "@/components/shared/chat/action-approval"
import { AnswerFeedback } from "@/components/shared/chat/answer-feedback"
import {
  ATTACHMENT_ACCEPT,
  PendingAttachments,
  SentAttachments,
  type PendingFile,
} from "@/components/shared/chat/attachment-chips"
import { ErrorState } from "@/components/shared/error-state"
import { Button } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"
import { Textarea } from "@/components/ui/textarea"
import { citedNumbers, parseAnswer, type Inline } from "@/lib/answer-format"
import {
  type ChatFileRef,
  replyMeta,
  type ChatDecision,
  type ChatMessageIn,
  type ChatProgress,
  type ChatReply,
  type ChatSourceRef,
  type ChatStepRef,
} from "@/lib/chat/types"
import type { AttachmentRef, ChatTurn, FeedbackInput, MessageFeedback } from "@/lib/chat/api"
import { API_BASE } from "@/lib/auth-urls"
import { formatBytes } from "@/lib/format"
import { translate } from "@/lib/i18n"

const CONTENT_MAX = 4000
const HISTORY_MAX = 20 // sunucu sınırı: son 20 ileti gönderilir

type Turn = ChatTurn

/** Kayıtlı konuşmada cevaba geri bildirim (ADR-036); taslak denemede verilmez. */
export interface ChatFeedback {
  canShare: boolean
  give: (seq: number, input: FeedbackInput) => Promise<MessageFeedback>
  withdraw: (seq: number) => Promise<void>
}

/** Cevabı veren asistan (ADR-039): avatar + ad; verilmezse "Asistan" yazar. */
export interface ChatSpeaker {
  name: string
  avatar: ReactNode
}

/** Sohbete dosya ekleme (ADR-038): yükleme ve kaldırma çağırandan; en çok `max` dosya. */
export interface ChatAttachments {
  upload: (file: File) => Promise<AttachmentRef>
  remove: (id: string) => Promise<void>
  max: number
}

/**
 * Asistanla sohbet (1.5, 1.6): cevap, kaynak atıfları ve adımlar. Veri çekmez — `send` dışarıdan gelir
 * (koleksiyonda yerleşik asistan, asistan ekranında kaydedilmemiş taslak). Konuşma geçmişi (ADR-032) çağıranda:
 * kayıtlı konuşma `initialTurns` ile açılır; sıfırlamak/başka konuşmaya geçmek için çağıran `key` değiştirir.
 */
export function ChatConversation({
  send,
  intro,
  examples = [],
  label,
  pendingLabel,
  showMeta = false,
  initialTurns = [],
  onNewChat,
  notice,
  feedback,
  attachments,
  speaker,
  approvals = false,
}: {
  /** `onProgress` verilirse cevap yazıldıkça gelir (akış); vermeyen çağıran tek seferlik döner.
   * `attachmentIds`: son iletiye eklenen dosyalar (yalnızca `attachments` verilen sohbette).
   * `action`: onay kartındaki karar (ADR-040; yalnızca `approvals` açık sohbette) */
  send: (
    messages: ChatMessageIn[],
    onProgress?: (p: ChatProgress) => void,
    attachmentIds?: string[],
    action?: ChatDecision
  ) => Promise<ChatReply>
  intro: string
  examples?: readonly string[]
  label?: string
  pendingLabel?: string
  /** Cevabın altında süre ve token (playground) */
  showMeta?: boolean
  /** Kayıtlı konuşmanın turları (yalnızca ilk kurulumda okunur) */
  initialTurns?: Turn[]
  /** Konuşma geçmişi varsa "Yeni sohbet" yeni konuşma açar (çağıran sohbeti yeniden kurar); yoksa ekran temizlenir */
  onNewChat?: () => void
  /** Sohbet altındaki bilgi notu (ör. kurum soru konularını açtıysa çalışana aydınlatma, ADR-033) */
  notice?: string
  /** Kayıtlı konuşmada cevap altında 👍/👎 (ADR-036) */
  feedback?: ChatFeedback
  /** Dosya ekleme (ADR-038; Sohbet ekranı) */
  attachments?: ChatAttachments
  /** Cevap başlığında asistanın avatarı ve adı (ADR-039) */
  speaker?: ChatSpeaker
  /** Onaylı yazma kartında Onayla / Vazgeç (ADR-040): yalnızca kayıtlı asistan konuşmasında */
  approvals?: boolean
}) {
  const { t } = useTranslation()
  label ??= t("Asistana sor")
  pendingLabel ??= t("Asistan dokümanlarda arıyor…")
  const [turns, setTurns] = useState<Turn[]>(initialTurns)
  const [draft, setDraft] = useState("")
  const [pending, setPending] = useState(false)
  const [live, setLive] = useState<{ text: string; steps: ChatStepRef[] }>({ text: "", steps: [] })
  const [error, setError] = useState<unknown>(null)
  const [files, setFiles] = useState<PendingFile[]>([])
  const [deciding, setDeciding] = useState<ChatDecision | null>(null)
  const [dragging, setDragging] = useState(false)
  const fileInput = useRef<HTMLInputElement>(null)
  const inputId = useId()
  const endRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    endRef.current?.scrollIntoView?.({ block: "nearest" })
  }, [turns.length, pending])

  async function run(history: Turn[], action?: ChatDecision) {
    setPending(true)
    setError(null)
    setLive({ text: "", steps: [] })
    const onProgress = (p: ChatProgress) =>
      setLive((cur) =>
        p.kind === "delta" ? { ...cur, text: cur.text + p.text } : { ...cur, steps: [...cur.steps, p.step] }
      )
    const last = history[history.length - 1]
    const attachmentIds = last?.role === "user" ? (last.attachments ?? []).map((a) => a.id) : []
    try {
      const result = await send(
        history.slice(-HISTORY_MAX).map((h) => ({ role: h.role, content: h.content })),
        onProgress,
        attachmentIds,
        action
      )
      setTurns([...history, { role: "assistant", content: result.answer, result }])
      setDeciding(null)
    } catch (e) {
      setError(e)
    } finally {
      setPending(false)
    }
  }

  /** Onay kartındaki karar (ADR-040): kullanıcının cevabı olarak yeni tur; işlem agent-service'te çalışır. */
  function decide(id: string, decision: ChatDecision["decision"]) {
    if (pending) return
    const action = { id, decision }
    const history: Turn[] = [
      ...turns,
      { role: "user", content: decision === "approve" ? t("Onaylıyorum.") : t("Vazgeçtim, yapma.") },
    ]
    setTurns(history)
    setDeciding(action)
    void run(history, action)
  }

  // Bir işlem için sonraki cevaplarda uygulanan karar (kart kilitlenir)
  const decisions = new Map<string, "approved" | "rejected" | "failed">()
  for (const turn of turns) {
    if (turn.role === "assistant" && turn.result.action) decisions.set(turn.result.action.id, turn.result.action.status)
  }

  const uploading = files.some((f) => f.status === "uploading")
  const ready = files.flatMap((f) => (f.status === "ready" ? [f.ref] : []))

  function submit(text: string) {
    const content = text.trim()
    if (!content || pending || uploading) return
    const history: Turn[] = [...turns, { role: "user", content, ...(ready.length ? { attachments: ready } : {}) }]
    setTurns(history)
    setDraft("")
    setFiles([])
    void run(history)
  }

  function addFiles(list: FileList | File[]) {
    if (!attachments) return
    const room = attachments.max - files.length
    for (const file of Array.from(list).slice(0, Math.max(0, room))) {
      const key = `${file.name}-${Date.now()}-${Math.random()}`
      setFiles((cur) => [...cur, { key, name: file.name, status: "uploading" }])
      attachments
        .upload(file)
        .then((ref) =>
          setFiles((cur) => cur.map((f) => (f.key === key ? { key, name: file.name, status: "ready", ref } : f)))
        )
        .catch((e: unknown) =>
          setFiles((cur) => cur.map((f) => (f.key === key ? { key, name: file.name, status: "error", error: e } : f)))
        )
    }
  }

  function removeFile(key: string) {
    const file = files.find((f) => f.key === key)
    if (file?.status === "ready") void attachments?.remove(file.ref.id).catch(() => undefined)
    setFiles((cur) => cur.filter((f) => f.key !== key))
  }

  function onPick(e: ChangeEvent<HTMLInputElement>) {
    if (e.target.files) addFiles(e.target.files)
    e.target.value = ""
  }

  function onDrop(e: DragEvent) {
    if (!attachments) return
    e.preventDefault()
    setDragging(false)
    addFiles(e.dataTransfer.files)
  }

  function onSubmit(e: FormEvent) {
    e.preventDefault()
    submit(draft)
  }

  function onKeyDown(e: KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
      e.preventDefault()
      submit(draft)
    }
  }

  return (
    <section aria-label={label} className="flex flex-col gap-4">
      {turns.length === 0 ? (
        <div className="flex flex-col gap-3 rounded-lg border border-dashed bg-card p-5">
          <p className="text-muted-foreground">{intro}</p>
          {examples.length > 0 && (
            <div className="flex flex-wrap gap-2">
              {examples.map((q) => (
                <Button
                  key={q}
                  variant="outline"
                  size="sm"
                  className="h-auto max-w-full py-1.5 text-left whitespace-normal"
                  onClick={() => submit(q)}
                >
                  {q}
                </Button>
              ))}
            </div>
          )}
        </div>
      ) : (
        <ol className="flex flex-col gap-4" aria-label={t("Sohbet")}>
          {turns.map((turn, i) =>
            turn.role === "user" ? (
              <li key={i} className="flex flex-col gap-1">
                <span className="text-[13px] text-muted-foreground">{t("Sen")}</span>
                {turn.attachments && <SentAttachments items={turn.attachments} />}
                <p className="text-sm break-words whitespace-pre-line">{turn.content}</p>
              </li>
            ) : (
              <li key={i} className="flex flex-col gap-1.5">
                <AssistantAnswer result={turn.result} showMeta={showMeta} speaker={speaker} />
                {turn.result.pending_action && (
                  <ActionApproval
                    action={turn.result.pending_action}
                    decided={
                      decisions.get(turn.result.pending_action.id) ??
                      (deciding?.id === turn.result.pending_action.id ? `deciding-${deciding.decision}` : undefined)
                    }
                    disabled={pending}
                    onDecide={approvals ? (decision) => decide(turn.result.pending_action!.id, decision) : undefined}
                  />
                )}
                {feedback && turn.result.message_seq != null && (
                  <AnswerFeedback
                    initial={turn.feedback}
                    canShare={feedback.canShare}
                    onGive={(input) => feedback.give(turn.result.message_seq as number, input)}
                    onWithdraw={() => feedback.withdraw(turn.result.message_seq as number)}
                  />
                )}
              </li>
            )
          )}
          {pending && (
            <li className="flex flex-col gap-2">
              {live.text ? (
                <StreamingAnswer text={live.text} speaker={speaker} />
              ) : (
                <div role="status" aria-live="polite" className="flex flex-col gap-2">
                  <span className="text-[13px] text-muted-foreground">
                    {live.steps.length ? stepLabel(live.steps[live.steps.length - 1]) + "…" : pendingLabel}
                  </span>
                  <Skeleton className="h-4 w-3/4 rounded-sm" />
                  <Skeleton className="h-4 w-1/2 rounded-sm" />
                </div>
              )}
            </li>
          )}
        </ol>
      )}

      {error != null && !pending && <ErrorState error={error} onRetry={() => void run(turns, deciding ?? undefined)} />}
      <div ref={endRef} />

      <form
        onSubmit={onSubmit}
        className={
          dragging ? "flex flex-col gap-2 rounded-lg outline-2 outline-offset-4 outline-primary" : "flex flex-col gap-2"
        }
        onDragOver={
          attachments
            ? (e) => {
                e.preventDefault()
                setDragging(true)
              }
            : undefined
        }
        onDragLeave={attachments ? () => setDragging(false) : undefined}
        onDrop={attachments ? onDrop : undefined}
      >
        <label htmlFor={inputId} className="sr-only">
          {label}
        </label>
        <Textarea
          id={inputId}
          value={draft}
          maxLength={CONTENT_MAX}
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={onKeyDown}
          placeholder={t("Sorunu yaz… (Enter gönderir, Shift+Enter yeni satır)")}
          rows={2}
          disabled={pending}
          className="max-h-40"
        />
        {attachments && <PendingAttachments files={files} onRemove={removeFile} />}
        <div className="flex flex-wrap items-center gap-2">
          {attachments && (
            <>
              <input
                ref={fileInput}
                type="file"
                multiple
                accept={ATTACHMENT_ACCEPT}
                className="sr-only"
                tabIndex={-1}
                aria-hidden
                onChange={onPick}
              />
              <Button
                type="button"
                variant="outline"
                size="icon"
                aria-label={t("Dosya ekle")}
                title={t("Dosya ekle (PDF, Word, Excel, PowerPoint, metin; en çok {{max}})", { max: attachments.max })}
                disabled={pending || files.length >= attachments.max}
                onClick={() => fileInput.current?.click()}
              >
                <PaperclipIcon aria-hidden />
              </Button>
            </>
          )}
          <Button type="submit" disabled={pending || uploading || !draft.trim()}>
            <SendIcon aria-hidden />
            {pending ? t("Yanıt bekleniyor…") : t("Gönder")}
          </Button>
          {turns.length > 0 && (
            <Button
              type="button"
              variant="ghost"
              disabled={pending}
              onClick={() => {
                if (onNewChat) return onNewChat()
                setTurns([])
                setError(null)
              }}
            >
              {t("Yeni sohbet")}
            </Button>
          )}
        </div>
        {notice && <p className="text-xs text-muted-foreground">{notice}</p>}
      </form>
    </section>
  )
}

/** Yazılmakta olan cevap: atıflar bitince bağlanır (kaynak listesi `done` ile gelir). */
function SpeakerLabel({ speaker, fallback }: { speaker?: ChatSpeaker; fallback: string }) {
  if (!speaker) return <span className="text-[13px] text-muted-foreground">{fallback}</span>
  return (
    <span className="flex items-center gap-2 text-[13px] font-medium">
      {speaker.avatar}
      <span className="truncate">{speaker.name}</span>
      {fallback !== speaker.name && <span className="font-normal text-muted-foreground">{fallback}</span>}
    </span>
  )
}

function StreamingAnswer({ text, speaker }: { text: string; speaker?: ChatSpeaker }) {
  const { t } = useTranslation()
  return (
    <div className="flex flex-col gap-2 rounded-lg border bg-card p-4" aria-busy="true">
      <SpeakerLabel speaker={speaker} fallback={speaker ? t("yazıyor…") : t("Asistan yazıyor…")} />
      <p className="text-sm leading-relaxed break-words whitespace-pre-line">
        {text}
        <span
          aria-hidden
          className="ml-0.5 inline-block h-4 w-1.5 animate-pulse rounded-sm bg-primary/70 align-text-bottom motion-reduce:animate-none"
        />
      </p>
    </div>
  )
}

function AssistantAnswer({
  result,
  showMeta,
  speaker,
}: {
  result: ChatReply
  showMeta: boolean
  speaker?: ChatSpeaker
}) {
  const meta = showMeta ? replyMeta(result) : ""
  const cited = citedNumbers(result.answer)
  const sources = result.sources.filter((s) => cited.has(s.n))
  // Model kaynağı olmayan bir numara yazarsa gösterilmez (uydurma atıf, docs/06)
  const known = new Set(result.sources.map((s) => s.n))
  const sourceId = useId()
  const { t } = useTranslation()
  return (
    <div className="flex flex-col gap-2 rounded-lg border bg-card p-4">
      <SpeakerLabel speaker={speaker} fallback={speaker ? speaker.name : t("Asistan")} />
      <div className="flex flex-col gap-2 text-sm leading-relaxed break-words">
        {parseAnswer(result.answer).map((block, i) =>
          block.kind === "list" ? (
            <ul key={i} className="flex list-disc flex-col gap-1 pl-5">
              {block.items.map((item, j) => (
                <li key={j}>
                  <InlineParts parts={item} sourceId={sourceId} known={known} />
                </li>
              ))}
            </ul>
          ) : (
            <p key={i} className="whitespace-pre-line">
              <InlineParts parts={block.parts} sourceId={sourceId} known={known} />
            </p>
          )
        )}
      </div>
      {sources.length > 0 && (
        <div className="flex flex-col gap-1 border-t pt-2">
          <span className="text-[13px] text-muted-foreground">{t("Kaynaklar")}</span>
          <ol className="flex flex-col gap-1">
            {sources.map((s) => (
              <li key={s.n} id={`${sourceId}-${s.n}`} className="text-[13px] break-words">
                <span className="text-muted-foreground tabular-nums">[{s.n}]</span> {sourceLabel(s)}
              </li>
            ))}
          </ol>
        </div>
      )}
      {result.not_found && <NotFoundNote notFound={result.not_found} />}
      <FailedSystems steps={result.steps} />
      <EmptySystems steps={result.steps} />
      {result.files && result.files.length > 0 && <GeneratedFiles files={result.files} />}
      {result.steps.length > 0 && <Steps steps={result.steps} />}
      {meta && <p className="text-xs text-muted-foreground tabular-nums">{meta}</p>}
    </div>
  )
}

function InlineParts({ parts, sourceId, known }: { parts: Inline[]; sourceId: string; known: Set<number> }) {
  const { t } = useTranslation()
  return (
    <>
      {parts.map((p, i) => (
        <Fragment key={i}>
          {p.kind === "text" ? (
            p.text
          ) : p.kind === "bold" ? (
            <span className="font-medium">{p.text}</span>
          ) : !known.has(p.n) ? null : (
            <a
              href={`#${sourceId}-${p.n}`}
              className="mx-px align-super text-[12px] text-primary underline-offset-2 hover:underline"
              aria-label={t("Kaynak {{n}}", { n: p.n })}
            >
              [{p.n}]
            </a>
          )}
        </Fragment>
      ))}
    </>
  )
}

function Steps({ steps }: { steps: ChatStepRef[] }) {
  const { t } = useTranslation()
  return (
    <details className="text-[13px] text-muted-foreground">
      <summary className="w-fit cursor-pointer select-none hover:text-foreground">
        {t("{{count}} adım attı", { count: steps.length })}
      </summary>
      <StepItems steps={steps} />
    </details>
  )
}

/** Adım listesi (sohbet ve değerlendirme sonucu): araç, girdi, sonuç; alt asistanın adımları iç içe (ADR-047). */
export function StepItems({ steps }: { steps: ChatStepRef[] }) {
  const { t } = useTranslation()
  return (
    <ol className="mt-1 flex flex-col gap-0.5 pl-4">
      {steps.map((s, i) => (
        <li key={i} className="list-decimal break-words">
          {s.dry_run && (
            <span className="mr-1.5 rounded bg-warning/15 px-1.5 py-px text-[11px] font-semibold tracking-wide text-warning">
              {t("KURU")}
            </span>
          )}
          {stepLabel(s)}
          {!s.ok && ` — ${failureLabel(s.error)}`}
          {!s.ok && s.message && `: “${s.message}”`}
          {s.ok && s.empty && s.tool !== "arac_ara" && ` — ${t("sonuç boş")}`}
          {s.ok &&
            !s.empty &&
            s.count != null &&
            s.tool !== "arac_ara" &&
            ` — ${t("{{count}} kayıt", { count: s.count })}`}
          {s.tool === "kod_calistir" && typeof s.arguments.kod === "string" && (
            <div className="mt-1 mb-1 flex flex-col gap-1">
              <pre className="max-h-48 overflow-auto rounded-md border bg-muted/40 p-2 font-mono text-xs whitespace-pre-wrap text-foreground">
                {s.arguments.kod}
              </pre>
              {s.output && (
                <pre
                  aria-label={t("Çıktı")}
                  className="max-h-48 overflow-auto rounded-md border bg-card p-2 font-mono text-xs whitespace-pre-wrap"
                >
                  {s.output}
                </pre>
              )}
            </div>
          )}
          {s.steps && s.steps.length > 0 && <StepItems steps={s.steps} />}
          {s.tool.startsWith("mcp:") && Object.keys(s.arguments).length > 0 && (
            <dl className="mt-0.5 mb-1 grid grid-cols-[auto_minmax(0,1fr)] gap-x-2 font-mono text-xs" translate="no">
              {Object.entries(s.arguments).map(([k, v]) => (
                <Fragment key={k}>
                  <dt className="text-muted-foreground">{k}:</dt>
                  <dd className="break-all text-foreground">{typeof v === "string" ? v : JSON.stringify(v)}</dd>
                </Fragment>
              ))}
            </dl>
          )}
        </li>
      ))}
    </ol>
  )
}

/** Başarısız adımın nedeni (ADR-031): içerik ya da bağlı sistemin ham hatası gösterilmez. */
function failureLabel(error: string | null | undefined): string {
  switch (error) {
    case "unreachable":
      return translate("ulaşılamadı")
    case "tool_error":
      return translate("sistem hata döndü")
    case "timeout":
      return translate("zaman aşımı")
    case "rejected":
      return translate("kullanıcı vazgeçti")
    case "policy_denied":
      return translate("kurum kuralı engelledi")
    default:
      return translate("başarısız")
  }
}

/** Bağlı sisteme (MCP) ulaşılamadıysa adımlar kapalıyken de görünsün: cevap o sistem olmadan verildi. */
function FailedSystems({ steps }: { steps: ChatStepRef[] }) {
  const { t } = useTranslation()
  const failed = new Map<string, { error: string | null | undefined; message: string | null | undefined }>()
  for (const s of steps) {
    if (s.tool.startsWith("mcp:") && !s.ok && s.error !== "rejected")
      failed.set(s.tool.slice(4).split("/")[0], { error: s.error, message: s.message })
  }
  if (failed.size === 0) return null
  return (
    <ul className="flex flex-col gap-1 rounded-md bg-warning/10 px-3 py-2 text-[13px]">
      {[...failed].map(([name, { error, message }]) => (
        <li key={name} className="break-words">
          {error === "policy_denied"
            ? t("{{name}}: kurum kuralı bu işlemi engelledi.", { name })
            : t("{{name}}: {{reason}}. Cevap bu sistemin verisi olmadan verildi.", {
                name,
                reason: failureLabel(error),
              })}
          {message && error === "policy_denied" ? (
            <span className="mt-0.5 block text-xs text-muted-foreground">{t("Kural: {{message}}", { message })}</span>
          ) : (
            message && (
              <span className="mt-0.5 block font-mono text-xs text-muted-foreground" translate="no">
                {t("Sistemin hatası: {{message}}", { message })}
              </span>
            )
          )}
        </li>
      ))}
    </ul>
  )
}

/** Bağlı sistem boş sonuç döndüyse adımlar kapalıyken de görünsün: kullanıcı sorgunun boş döndüğünü bilir. */
function EmptySystems({ steps }: { steps: ChatStepRef[] }) {
  const { t } = useTranslation()
  const names = [
    ...new Set(steps.filter((s) => s.tool.startsWith("mcp:") && s.ok && s.empty).map((s) => s.tool.slice(4))),
  ]
  if (names.length === 0) return null
  return (
    <p className="text-[13px] text-muted-foreground">
      {t("Bağlı sistem boş sonuç döndü: {{names}}. Sorguyu görmek için adımları aç.", { names: names.join(", ") })}
    </p>
  )
}

/** "Bulamadım" cevabında nerede arandığı: kullanıcı doğru koleksiyonun bağlı olup olmadığını görür. */
function NotFoundNote({ notFound }: { notFound: NonNullable<ChatReply["not_found"]> }) {
  const { t } = useTranslation()
  if (notFound.collections.length === 0) return null
  return (
    <p className="text-[13px] text-muted-foreground">
      {t("Aranan koleksiyonlar: {{names}}", { names: notFound.collections.join(", ") })}
    </p>
  )
}

function sourceLabel(s: ChatSourceRef): string {
  const parts = [
    s.filename,
    s.heading_path.join(" › "),
    s.page_from != null ? translate("s.{{page}}", { page: s.page_from }) : "",
  ]
  return parts.filter(Boolean).join(" · ")
}

/** Sandbox'ın teslim ettiği dosyalar (ADR-042): her zaman indirme, satır içi açılmaz. */
function GeneratedFiles({ files }: { files: ChatFileRef[] }) {
  const { t } = useTranslation()
  return (
    <ul className="flex flex-wrap gap-2" aria-label={t("Üretilen dosyalar")}>
      {files.map((f) => (
        <li key={f.id}>
          <a
            href={`${API_BASE}/files/${encodeURIComponent(f.id)}`}
            download={f.name}
            className="inline-flex max-w-full items-center gap-2 rounded-lg border bg-card px-3 py-2 text-sm shadow-xs transition-colors hover:bg-muted/50 focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"
          >
            <DownloadIcon aria-hidden className="size-4 shrink-0 text-primary" />
            <span className="truncate font-medium">{f.name}</span>
            <span className="shrink-0 text-xs text-muted-foreground">{formatBytes(f.size)}</span>
          </a>
        </li>
      ))}
    </ul>
  )
}

function stepLabel(s: ChatStepRef): string {
  const a = s.arguments
  switch (s.tool) {
    case "kod_calistir":
      return translate("Kod çalıştırdı ({{lang}})", { lang: String(a.dil ?? "python") })
    case "dosya_yaz":
      return translate("Dosya yazdı: {{path}}", { path: String(a.yol ?? "") })
    case "dosya_oku":
      return translate("Dosya okudu: {{path}}", { path: String(a.yol ?? "") })
    case "dosyalari_listele":
      return translate("Çalışma alanındaki dosyalara baktı")
    case "search_documents":
      return translate("Dokümanlarda aradı: “{{query}}”", { query: String(a.query ?? "") })
    case "list_documents":
      return translate("Doküman listesine baktı")
    case "get_document":
      return translate("Bir dokümanın tamamını okudu")
    case "calculate":
      return translate("Hesapladı: {{expression}}", { expression: String(a.expression ?? "") })
    case "arac_ara":
      return translate("Araç aradı: “{{query}}” — {{count}} araç bulundu", {
        query: String(a.sorgu ?? ""),
        count: s.count ?? 0,
      })
    default:
      if (s.tool.startsWith("asistan:"))
        return a.soru
          ? translate("Asistana sordu: {{name}} — “{{question}}”", { name: s.tool.slice(8), question: String(a.soru) })
          : translate("Asistana sordu: {{name}}", { name: s.tool.slice(8) })
      if (s.tool.startsWith("skill:"))
        return a.dosya
          ? translate("Skill dosyasını okudu: {{name}} · {{file}}", { name: s.tool.slice(6), file: String(a.dosya) })
          : translate("Skill yüklendi: {{name}}", { name: s.tool.slice(6) })
      return s.tool.startsWith("mcp:")
        ? s.dry_run
          ? translate("Kuru çalıştırdı (gerçek sisteme gitmedi): {{name}}", { name: s.tool.slice(4) })
          : s.pending
            ? translate("Onayını istedi: {{name}}", { name: s.tool.slice(4) })
            : translate("Bağlı sistemi sorguladı: {{name}}", { name: s.tool.slice(4) })
        : s.tool
  }
}
