import { useEffect, useId, useRef, useState } from "react"
import { cn } from "cn"
import type { FormEvent, KeyboardEvent } from "react"
import { PaperclipIcon, SendIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { ActionApproval } from "@/components/shared/chat/action-approval"
import { AnswerFeedback } from "@/components/shared/chat/answer-feedback"
import { ATTACHMENT_ACCEPT, PendingAttachments, SentAttachments } from "@/components/shared/chat/attachment-chips"
import { ErrorState } from "@/components/shared/error-state"
import { Button } from "@/components/ui/button"
import { Textarea } from "@/components/ui/textarea"
import type { ChatDecision, ChatMessageIn, ChatProgress, ChatReply, ChatStepRef } from "@/lib/chat/types"
import type { ChatTurn } from "@/lib/chat/api"
import { AssistantAnswer } from "./answer"
import { NextSteps } from "./answer-summary"
import { JumpToEnd, LiveAnswer, StopButton, useAtBottom } from "./live-answer"
import { usePendingFiles } from "./use-pending-files"
import type { ChatActivity, ChatAttachments, ChatFeedback, ChatSpeaker } from "./conversation-types"

const CONTENT_MAX = 4000
const HISTORY_MAX = 20 // sunucu sınırı: son 20 ileti gönderilir
type Turn = ChatTurn
export type { ChatActivity, ChatAttachments, ChatFeedback, ChatSpeaker }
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
  onActivity,
  surface = "page",
}: {
  /** `onProgress` verilirse cevap yazıldıkça gelir (akış); vermeyen çağıran tek seferlik döner.
   * `attachmentIds`: son iletiye eklenen dosyalar (yalnızca `attachments` verilen sohbette).
   * `action`: onay kartındaki karar (ADR-040; yalnızca `approvals` açık sohbette)
   * `signal`: Durdur'da kesilir; akış biter, tur kaydedilmez */
  send: (
    messages: ChatMessageIn[],
    onProgress?: (p: ChatProgress) => void,
    attachmentIds?: string[],
    action?: ChatDecision,
    signal?: AbortSignal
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
  /** Verilirse plan ve adımlar sohbette değil, çağıranın panelinde gösterilir */
  onActivity?: (activity: ChatActivity) => void
  /** Yapışkan yazı kutusunun zemini: sayfa (Sohbet) ya da kart (Playground) */
  surface?: "page" | "card"
}) {
  const { t } = useTranslation()
  label ??= t("Asistana sor")
  // Adım gelince adımın adı görünür (ör. kod çalıştırma); öncesinde genel ifade (SB: doküman araması varsayılmaz)
  pendingLabel ??= t("Asistan çalışıyor…")
  const [turns, setTurns] = useState<Turn[]>(initialTurns)
  const [draft, setDraft] = useState("")
  const [pending, setPending] = useState(false)
  const [live, setLive] = useState<{ text: string; steps: ChatStepRef[] }>({ text: "", steps: [] })
  const [error, setError] = useState<unknown>(null)
  const [stopped, setStopped] = useState(false)
  const abort = useRef<AbortController | null>(null)
  const [deciding, setDeciding] = useState<ChatDecision | null>(null)
  const fileInput = useRef<HTMLInputElement>(null)
  const { files, uploading, ready, dragging, dropProps, onPick, remove, clear, restore } = usePendingFiles(attachments)
  const inputId = useId()
  const endRef = useRef<HTMLDivElement>(null)

  const { atBottom, latest: atBottomNow } = useAtBottom(endRef)
  const toEnd = () => endRef.current?.scrollIntoView?.({ block: "nearest" })
  // Gönderince sona inilir; cevap gelirken ve bitince kullanıcı yukarıda okuyorsa yeri korunur
  useEffect(() => {
    if (pending || atBottomNow.current) endRef.current?.scrollIntoView?.({ block: "nearest" })
  }, [turns.length, pending, atBottomNow])

  const lastTurn = turns[turns.length - 1]
  const lastReply = lastTurn?.role === "assistant" ? lastTurn.result : null
  const failed = error != null && !pending
  const unsettled = pending || failed || stopped
  useEffect(() => {
    onActivity?.({
      pending,
      failed,
      stopped,
      steps: unsettled ? live.steps : (lastReply?.steps ?? []),
      reply: unsettled ? null : lastReply,
    })
  }, [onActivity, pending, failed, stopped, unsettled, live.steps, lastReply])

  async function run(history: Turn[], action?: ChatDecision) {
    const controller = new AbortController()
    abort.current = controller
    setPending(true)
    setError(null)
    setStopped(false)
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
        action,
        controller.signal
      )
      setTurns([...history, { role: "assistant", content: result.answer, result }])
      setDeciding(null)
    } catch (e) {
      if (controller.signal.aborted) setStopped(true)
      else setError(e)
    } finally {
      abort.current = null
      setPending(false)
    }
  }

  /** Durdur: akış kesilir; yazılan soru ve ekleri kutuya döner, cevapsız tur sonraki gönderimde düşer. */
  function stop() {
    if (!abort.current) return
    abort.current.abort()
    const last = turns[turns.length - 1]
    if (last?.role === "user" && !deciding) {
      setDraft(last.content)
      restore(last.attachments ?? [])
    }
  }
  useEffect(() => {
    if (!pending) return
    const onKey = (e: globalThis.KeyboardEvent) => {
      if (e.key === "Escape") stop()
    }
    window.addEventListener("keydown", onKey)
    return () => window.removeEventListener("keydown", onKey)
  })
  /** Durdurulan turun sorusu geçmişte kalmaz (cevabı yok): yeni gönderim onun yerine geçer. */
  const settled = () => (stopped && turns[turns.length - 1]?.role === "user" ? turns.slice(0, -1) : turns)

  /** Onay kartındaki karar (ADR-040): kullanıcının cevabı olarak yeni tur; işlem agent-service'te çalışır. */
  function decide(
    id: string,
    decision: ChatDecision["decision"],
    extra?: { args?: Record<string, unknown>; message?: string }
  ) {
    if (pending) return
    const action: ChatDecision = { id, decision, ...extra }
    const said = {
      approve: t("Onaylıyorum."),
      reject: t("Vazgeçtim, yapma."),
      edit: t("Düzenleyip onaylıyorum."),
      respond: extra?.message ?? "",
    }[decision]
    const history: Turn[] = [...settled(), { role: "user", content: said }]
    setTurns(history)
    setDeciding(action)
    void run(history, action)
  }

  // Bir işlem için sonraki cevaplarda uygulanan karar (kart kilitlenir)
  const decisions = new Map<string, "approved" | "rejected" | "failed">()
  for (const turn of turns) {
    if (turn.role === "assistant" && turn.result.action) decisions.set(turn.result.action.id, turn.result.action.status)
  }

  function submit(text: string) {
    const content = text.trim()
    if (!content || pending || uploading) return
    const history: Turn[] = [...settled(), { role: "user", content, ...(ready.length ? { attachments: ready } : {}) }]
    setTurns(history)
    setDraft("")
    clear()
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
                {turn.attachments && <SentAttachments items={turn.attachments} />}
                <p className="text-sm break-words whitespace-pre-line">{turn.content}</p>
              </li>
            ) : (
              <li key={i} className="flex flex-col gap-1.5">
                <AssistantAnswer
                  result={turn.result}
                  showMeta={showMeta}
                  speaker={speaker}
                  detailsElsewhere={!!onActivity}
                />
                {turn.result.pending_action && (
                  <ActionApproval
                    action={turn.result.pending_action}
                    decided={
                      decisions.get(turn.result.pending_action.id) ??
                      (deciding?.id === turn.result.pending_action.id
                        ? deciding.decision === "approve" || deciding.decision === "edit"
                          ? "deciding-approve"
                          : "deciding-reject"
                        : undefined)
                    }
                    disabled={pending}
                    onDecide={
                      approvals
                        ? (decision, extra) => decide(turn.result.pending_action!.id, decision, extra)
                        : undefined
                    }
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
          {(pending || stopped) && (
            <LiveAnswer
              live={live}
              stopped={stopped}
              showPlan={!onActivity}
              speaker={speaker}
              pendingLabel={pendingLabel}
            />
          )}
        </ol>
      )}

      {error != null && !pending && <ErrorState error={error} onRetry={() => void run(turns, deciding ?? undefined)} />}

      <NextSteps reply={pending || stopped ? null : lastReply} disabled={uploading} onPick={submit} />
      <form
        onSubmit={onSubmit}
        className={cn(
          // Yapışkan: cevap uzasa da yazı kutusu ve Durdur ekranda kalır
          "sticky bottom-0 z-10 -mx-1 flex flex-col gap-2 border-t px-1 pt-3 pb-3",
          surface === "card" ? "bg-card" : "bg-background",
          dragging && "rounded-lg outline-2 outline-offset-4 outline-primary"
        )}
        {...dropProps}
      >
        {!atBottom && turns.length > 0 && <JumpToEnd onJump={toEnd} />}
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
        {attachments && <PendingAttachments files={files} onRemove={remove} />}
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
          {pending ? (
            <StopButton onStop={stop} />
          ) : (
            <Button type="submit" className="min-h-11 sm:min-h-9" disabled={uploading || !draft.trim()}>
              <SendIcon aria-hidden />
              {t("Gönder")}
            </Button>
          )}
          {turns.length > 0 && (
            <Button
              type="button"
              variant="ghost"
              disabled={pending}
              onClick={() => {
                if (onNewChat) return onNewChat()
                setTurns([])
                setError(null)
                setStopped(false)
              }}
            >
              {t("Yeni sohbet")}
            </Button>
          )}
        </div>
        {notice && <p className="text-xs text-muted-foreground">{notice}</p>}
      </form>
      <div ref={endRef} />
    </section>
  )
}
