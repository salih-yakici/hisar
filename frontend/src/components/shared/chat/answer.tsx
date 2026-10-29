/** Asistan cevabı: konuşan etiketi, akış, kaynaklı metin, "bulamadım" notu, üretilen dosyalar. */
import { Fragment, useId, useRef } from "react"
import { DownloadIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { citedNumbers, parseAnswer } from "@/lib/answer-format"
import type { Inline } from "@/lib/answer-format"
import type { ChatFileRef, ChatReply, ChatSourceRef } from "@/lib/chat/types"
import { replyMeta } from "@/lib/chat/types"
import { API_BASE } from "@/lib/auth-urls"
import { formatBytes } from "@/lib/format"
import { translate } from "@/lib/i18n"
import type { ChatSpeaker } from "./chat-conversation"
import { Steps, FailedSystems, EmptySystems, PlanCard, latestPlan } from "./steps"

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
export function StreamingAnswer({ text, speaker }: { text: string; speaker?: ChatSpeaker }) {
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
export function AssistantAnswer({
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
  const sourcesRef = useRef<HTMLDetailsElement>(null)
  // Liste kapalı başlar (TL, 2026-10-16); metindeki [n] atfı listeyi açıp o kaynağa gider
  const openSources = () => {
    if (sourcesRef.current) sourcesRef.current.open = true
  }
  const { t } = useTranslation()
  const plan = latestPlan(result.steps)
  return (
    <div className="flex flex-col gap-2 rounded-lg border bg-card p-4">
      <SpeakerLabel speaker={speaker} fallback={speaker ? speaker.name : t("Asistan")} />
      {plan && plan.length > 0 && <PlanCard items={plan} />}
      <div className="flex flex-col gap-2 text-sm leading-relaxed break-words">
        {parseAnswer(result.answer).map((block, i) =>
          block.kind === "list" ? (
            <ul key={i} className="flex list-disc flex-col gap-1 pl-5">
              {block.items.map((item, j) => (
                <li key={j}>
                  <InlineParts parts={item} sourceId={sourceId} known={known} onCite={openSources} />
                </li>
              ))}
            </ul>
          ) : (
            <p key={i} className="whitespace-pre-line">
              <InlineParts parts={block.parts} sourceId={sourceId} known={known} onCite={openSources} />
            </p>
          )
        )}
      </div>
      {sources.length > 0 && (
        <details ref={sourcesRef} className="border-t pt-2">
          <summary className="w-fit cursor-pointer text-[13px] text-muted-foreground select-none hover:text-foreground">
            {t("Kaynaklar ({{count}})", { count: sources.length })}
          </summary>
          <ol className="mt-1 flex flex-col gap-1">
            {sources.map((s) => (
              <li key={s.n} id={`${sourceId}-${s.n}`} className="text-[13px] break-words">
                <span className="text-muted-foreground tabular-nums">[{s.n}]</span> {sourceLabel(s)}
              </li>
            ))}
          </ol>
        </details>
      )}
      {result.not_found && <NotFoundNote notFound={result.not_found} />}
      <FailedSystems steps={result.steps} />
      <EmptySystems steps={result.steps} />
      {result.files && result.files.length > 0 && <GeneratedFiles files={result.files} />}
      {result.steps.length > 0 && (
        <Steps steps={result.steps} documents={new Map(result.sources.map((s) => [s.document_id, s.filename]))} />
      )}
      {meta && <p className="text-xs text-muted-foreground tabular-nums">{meta}</p>}
    </div>
  )
}
function InlineParts({
  parts,
  sourceId,
  known,
  onCite,
}: {
  parts: Inline[]
  sourceId: string
  known: Set<number>
  onCite: () => void
}) {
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
              onClick={onCite}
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
function sourceLabel(s: ChatSourceRef): string {
  const parts = [
    s.filename,
    s.heading_path.join(" › "),
    s.page_from != null ? translate("s.{{page}}", { page: s.page_from }) : "",
  ]
  return parts.filter(Boolean).join(" · ")
}
