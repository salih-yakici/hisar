import { Fragment, useEffect, useId, useRef, useState, type FormEvent, type KeyboardEvent } from "react"
import { SendIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { AnswerFeedback } from "@/components/shared/answer-feedback"
import { ErrorState } from "@/components/shared/error-state"
import { Button } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"
import { Textarea } from "@/components/ui/textarea"
import { citedNumbers, parseAnswer, type Inline } from "@/lib/answer-format"
import {
  replyMeta,
  type ChatMessageIn,
  type ChatProgress,
  type ChatReply,
  type ChatSourceRef,
  type ChatStepRef,
} from "@/lib/chat"
import type { ChatTurn, FeedbackInput, MessageFeedback } from "@/lib/conversations"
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
}: {
  /** `onProgress` verilirse cevap yazıldıkça gelir (akış); vermeyen çağıran tek seferlik döner */
  send: (messages: ChatMessageIn[], onProgress?: (p: ChatProgress) => void) => Promise<ChatReply>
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
}) {
  const { t } = useTranslation()
  label ??= t("Asistana sor")
  pendingLabel ??= t("Asistan dokümanlarda arıyor…")
  const [turns, setTurns] = useState<Turn[]>(initialTurns)
  const [draft, setDraft] = useState("")
  const [pending, setPending] = useState(false)
  const [live, setLive] = useState<{ text: string; steps: ChatStepRef[] }>({ text: "", steps: [] })
  const [error, setError] = useState<unknown>(null)
  const inputId = useId()
  const endRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    endRef.current?.scrollIntoView?.({ block: "nearest" })
  }, [turns.length, pending])

  async function run(history: Turn[]) {
    setPending(true)
    setError(null)
    setLive({ text: "", steps: [] })
    const onProgress = (p: ChatProgress) =>
      setLive((cur) =>
        p.kind === "delta" ? { ...cur, text: cur.text + p.text } : { ...cur, steps: [...cur.steps, p.step] }
      )
    try {
      const result = await send(
        history.slice(-HISTORY_MAX).map((h) => ({ role: h.role, content: h.content })),
        onProgress
      )
      setTurns([...history, { role: "assistant", content: result.answer, result }])
    } catch (e) {
      setError(e)
    } finally {
      setPending(false)
    }
  }

  function submit(text: string) {
    const content = text.trim()
    if (!content || pending) return
    const history: Turn[] = [...turns, { role: "user", content }]
    setTurns(history)
    setDraft("")
    void run(history)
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
                <p className="text-sm break-words whitespace-pre-line">{turn.content}</p>
              </li>
            ) : (
              <li key={i} className="flex flex-col gap-1.5">
                <AssistantAnswer result={turn.result} showMeta={showMeta} />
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
                <StreamingAnswer text={live.text} />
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

      {error != null && !pending && <ErrorState error={error} onRetry={() => void run(turns)} />}
      <div ref={endRef} />

      <form onSubmit={onSubmit} className="flex flex-col gap-2">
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
        <div className="flex flex-wrap items-center gap-2">
          <Button type="submit" disabled={pending || !draft.trim()}>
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
function StreamingAnswer({ text }: { text: string }) {
  const { t } = useTranslation()
  return (
    <div className="flex flex-col gap-2 rounded-lg border bg-card p-4" aria-busy="true">
      <span className="text-[13px] text-muted-foreground">{t("Asistan yazıyor…")}</span>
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

function AssistantAnswer({ result, showMeta }: { result: ChatReply; showMeta: boolean }) {
  const meta = showMeta ? replyMeta(result) : ""
  const cited = citedNumbers(result.answer)
  const sources = result.sources.filter((s) => cited.has(s.n))
  // Model kaynağı olmayan bir numara yazarsa gösterilmez (uydurma atıf, docs/06)
  const known = new Set(result.sources.map((s) => s.n))
  const sourceId = useId()
  const { t } = useTranslation()
  return (
    <div className="flex flex-col gap-2 rounded-lg border bg-card p-4">
      <span className="text-[13px] text-muted-foreground">{t("Asistan")}</span>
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
      <ol className="mt-1 flex flex-col gap-0.5 pl-4">
        {steps.map((s, i) => (
          <li key={i} className="list-decimal break-words">
            {stepLabel(s)}
            {!s.ok && ` — ${failureLabel(s.error)}`}
          </li>
        ))}
      </ol>
    </details>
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
    default:
      return translate("başarısız")
  }
}

/** Bağlı sisteme (MCP) ulaşılamadıysa adımlar kapalıyken de görünsün: cevap o sistem olmadan verildi. */
function FailedSystems({ steps }: { steps: ChatStepRef[] }) {
  const { t } = useTranslation()
  const failed = new Map<string, string | null | undefined>()
  for (const s of steps) {
    if (s.tool.startsWith("mcp:") && !s.ok) failed.set(s.tool.slice(4).split("/")[0], s.error)
  }
  if (failed.size === 0) return null
  return (
    <ul className="flex flex-col gap-1 rounded-md bg-warning/10 px-3 py-2 text-[13px]">
      {[...failed].map(([name, error]) => (
        <li key={name}>
          {t("{{name}}: {{reason}}. Cevap bu sistemin verisi olmadan verildi.", {
            name,
            reason: failureLabel(error),
          })}
        </li>
      ))}
    </ul>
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

function stepLabel(s: ChatStepRef): string {
  const a = s.arguments
  switch (s.tool) {
    case "search_documents":
      return translate("Dokümanlarda aradı: “{{query}}”", { query: String(a.query ?? "") })
    case "list_documents":
      return translate("Doküman listesine baktı")
    case "get_document":
      return translate("Bir dokümanın tamamını okudu")
    case "calculate":
      return translate("Hesapladı: {{expression}}", { expression: String(a.expression ?? "") })
    default:
      return s.tool.startsWith("mcp:")
        ? translate("Bağlı sistemi sorguladı: {{name}}", { name: s.tool.slice(4) })
        : s.tool
  }
}
