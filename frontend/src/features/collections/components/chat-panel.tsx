import { Fragment, useEffect, useId, useRef, useState, type FormEvent, type KeyboardEvent } from "react"
import { SendIcon } from "lucide-react"

import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { Button } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"
import { Textarea } from "@/components/ui/textarea"
import { citedNumbers, parseAnswer, type Inline } from "../answer-format"
import { useAskAssistant } from "../hooks/use-collections"
import type { ChatOut, ChatSource, ChatStep } from "../types"

const CONTENT_MAX = 4000
const HISTORY_MAX = 20 // sunucu sınırı: son 20 ileti gönderilir

type Turn = { role: "user"; content: string } | { role: "assistant"; content: string; result: ChatOut }

const EXAMPLES = ["Bu koleksiyonda hangi dokümanlar var?", "En önemli süreleri ve tarihleri özetler misin?"]

/**
 * Asistana sor (1.5): doküman asistanı bu koleksiyondan cevap verir; attığı adımlar ve kaynaklar
 * cevabın altında. Sohbet sunucuda saklanmaz; sekmeden çıkınca biter.
 */
export function ChatPanel({ collectionId, readyCount }: { collectionId: string; readyCount: number }) {
  const ask = useAskAssistant()
  const [turns, setTurns] = useState<Turn[]>([])
  const [draft, setDraft] = useState("")
  const inputId = useId()
  const endRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    endRef.current?.scrollIntoView?.({ block: "nearest" })
  }, [turns.length, ask.isPending])

  function send(history: Turn[]) {
    const messages = history.slice(-HISTORY_MAX).map((t) => ({ role: t.role, content: t.content }))
    ask.mutate(
      { collectionId, messages },
      { onSuccess: (result) => setTurns([...history, { role: "assistant", content: result.answer, result }]) }
    )
  }

  function submit(text: string) {
    const content = text.trim()
    if (!content || ask.isPending) return
    const history: Turn[] = [...turns, { role: "user", content }]
    setTurns(history)
    setDraft("")
    send(history)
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

  if (readyCount === 0) {
    return (
      <EmptyState description="Asistan, işlenmiş dokümanlardan cevap verir. Bir doküman hazır olduğunda buradan sorabilirsin." />
    )
  }

  return (
    <section aria-label="Asistana sor" className="flex flex-col gap-4">
      {turns.length === 0 ? (
        <div className="flex flex-col gap-3 rounded-lg border border-dashed bg-card p-5">
          <p className="text-muted-foreground">
            Doküman asistanı bu koleksiyonda arar, cevabını kaynak numaralarıyla verir. Dokümanda olmayan bilgiyi
            uydurmaz.
          </p>
          <div className="flex flex-wrap gap-2">
            {EXAMPLES.map((q) => (
              <Button key={q} variant="outline" size="sm" onClick={() => submit(q)}>
                {q}
              </Button>
            ))}
          </div>
        </div>
      ) : (
        <ol className="flex flex-col gap-4" aria-label="Sohbet">
          {turns.map((turn, i) =>
            turn.role === "user" ? (
              <li key={i} className="flex flex-col gap-1">
                <span className="text-[13px] text-muted-foreground">Sen</span>
                <p className="text-sm break-words whitespace-pre-line">{turn.content}</p>
              </li>
            ) : (
              <li key={i}>
                <AssistantAnswer result={turn.result} />
              </li>
            )
          )}
          {ask.isPending && (
            <li className="flex flex-col gap-2" role="status" aria-live="polite">
              <span className="text-[13px] text-muted-foreground">Asistan dokümanlarda arıyor…</span>
              <Skeleton className="h-4 w-3/4 rounded-sm" />
              <Skeleton className="h-4 w-1/2 rounded-sm" />
            </li>
          )}
        </ol>
      )}

      {ask.isError && <ErrorState error={ask.error} onRetry={() => send(turns)} />}
      <div ref={endRef} />

      <form onSubmit={onSubmit} className="flex flex-col gap-2">
        <label htmlFor={inputId} className="sr-only">
          Asistana sor
        </label>
        <Textarea
          id={inputId}
          value={draft}
          maxLength={CONTENT_MAX}
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={onKeyDown}
          placeholder="Sorunu yaz… (Enter gönderir, Shift+Enter yeni satır)"
          rows={2}
          disabled={ask.isPending}
          className="max-h-40"
        />
        <div className="flex flex-wrap items-center gap-2">
          <Button type="submit" disabled={ask.isPending || !draft.trim()}>
            <SendIcon aria-hidden />
            {ask.isPending ? "Yanıt bekleniyor…" : "Gönder"}
          </Button>
          {turns.length > 0 && (
            <Button
              type="button"
              variant="ghost"
              disabled={ask.isPending}
              onClick={() => {
                setTurns([])
                ask.reset()
              }}
            >
              Yeni sohbet
            </Button>
          )}
        </div>
      </form>
    </section>
  )
}

function AssistantAnswer({ result }: { result: ChatOut }) {
  const cited = citedNumbers(result.answer)
  const sources = result.sources.filter((s) => cited.has(s.n))
  // Model kaynağı olmayan bir numara yazarsa gösterilmez (uydurma atıf, docs/06)
  const known = new Set(result.sources.map((s) => s.n))
  const sourceId = useId()
  return (
    <div className="flex flex-col gap-2 rounded-lg border bg-card p-4">
      <span className="text-[13px] text-muted-foreground">Asistan</span>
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
          <span className="text-[13px] text-muted-foreground">Kaynaklar</span>
          <ol className="flex flex-col gap-1">
            {sources.map((s) => (
              <li key={s.n} id={`${sourceId}-${s.n}`} className="text-[13px] break-words">
                <span className="text-muted-foreground tabular-nums">[{s.n}]</span> {sourceLabel(s)}
              </li>
            ))}
          </ol>
        </div>
      )}
      {result.steps.length > 0 && <Steps steps={result.steps} />}
    </div>
  )
}

function InlineParts({ parts, sourceId, known }: { parts: Inline[]; sourceId: string; known: Set<number> }) {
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
              aria-label={`Kaynak ${p.n}`}
            >
              [{p.n}]
            </a>
          )}
        </Fragment>
      ))}
    </>
  )
}

function Steps({ steps }: { steps: ChatStep[] }) {
  return (
    <details className="text-[13px] text-muted-foreground">
      <summary className="w-fit cursor-pointer select-none hover:text-foreground">{steps.length} adım attı</summary>
      <ol className="mt-1 flex flex-col gap-0.5 pl-4">
        {steps.map((s, i) => (
          <li key={i} className="list-decimal break-words">
            {stepLabel(s)}
            {!s.ok && " — başarısız"}
          </li>
        ))}
      </ol>
    </details>
  )
}

function sourceLabel(s: ChatSource): string {
  const parts = [s.filename, s.heading_path.join(" › "), s.page_from != null ? `s.${s.page_from}` : ""]
  return parts.filter(Boolean).join(" · ")
}

function stepLabel(s: ChatStep): string {
  const a = s.arguments as Record<string, unknown>
  switch (s.tool) {
    case "search_documents":
      return `Dokümanlarda aradı: “${String(a.query ?? "")}”`
    case "list_documents":
      return "Doküman listesine baktı"
    case "get_document":
      return "Bir dokümanın tamamını okudu"
    case "calculate":
      return `Hesapladı: ${String(a.expression ?? "")}`
    default:
      return s.tool
  }
}
