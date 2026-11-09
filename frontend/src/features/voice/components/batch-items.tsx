import { ChevronDownIcon } from "lucide-react"
import { useId, useState } from "react"
import { useTranslation } from "react-i18next"

import { StatusBadge } from "@/components/shared/status-badge"
import { Button } from "@/components/ui/button"
import { errorMessage, messageForCode } from "@/lib/errors"
import { useTranscript } from "../hooks/use-batches"
import type { BatchItem, Sentiment } from "../types"
import { SENTIMENT } from "./batch-status"

const clock = (s: number) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`

/** Toplu işin kayıtları: özet, duygu, konular; açılınca soruların cevabı ve zamanlı transkript. */
export function BatchItems({ batchId, items }: { batchId: string; items: BatchItem[] }) {
  return (
    <ul className="flex flex-col divide-y rounded-xl border bg-card">
      {items.map((item) => (
        <ItemRow key={item.id} batchId={batchId} item={item} />
      ))}
    </ul>
  )
}

function ItemRow({ batchId, item }: { batchId: string; item: BatchItem }) {
  const { t } = useTranslation()
  const id = useId()
  const [open, setOpen] = useState(false)
  const sentiment = item.sentiment ? SENTIMENT[item.sentiment as Sentiment] : null
  const hasTranscript = item.status === "done" || (item.status === "failed" && item.duration_s != null)
  return (
    <li className="flex flex-col gap-2 p-4">
      <div className="flex flex-wrap items-center gap-2">
        <span className="min-w-0 font-medium break-all">{item.filename}</span>
        {item.status === "pending" && <StatusBadge tone="warning">{t("Bekliyor")}</StatusBadge>}
        {item.status === "canceled" && <StatusBadge tone="neutral">{t("İşlenmedi")}</StatusBadge>}
        {item.status === "failed" && <StatusBadge tone="danger">{t("Başarısız")}</StatusBadge>}
        {sentiment && <StatusBadge tone={sentiment[1]}>{t(sentiment[0])}</StatusBadge>}
        {item.duration_s != null && (
          <span className="text-xs text-muted-foreground tabular-nums">{clock(item.duration_s)}</span>
        )}
      </div>
      {item.status === "failed" && item.error_code && (
        <p className="text-sm text-destructive">
          {messageForCode(item.error_code)}
          {hasTranscript ? ` ${t("Transkript yine okunabilir.")}` : ""}
        </p>
      )}
      {item.summary && <p className="text-sm leading-relaxed">{item.summary}</p>}
      {item.status === "done" && !item.summary && (
        <p className="text-sm text-muted-foreground">{t("Kayıtta konuşma algılanmadı.")}</p>
      )}
      {item.topics.length > 0 && (
        <ul className="flex flex-wrap gap-1.5" aria-label={t("Konular")}>
          {item.topics.map((topic) => (
            <li key={topic} className="rounded-full border px-2 py-0.5 text-xs">
              {topic}
            </li>
          ))}
        </ul>
      )}
      {hasTranscript && (
        <Button
          size="sm"
          variant="ghost"
          className="self-start"
          aria-expanded={open}
          aria-controls={id}
          onClick={() => setOpen((v) => !v)}
        >
          <ChevronDownIcon aria-hidden className={open ? "rotate-180" : undefined} />
          {open ? t("Ayrıntıyı gizle") : t("Cevaplar ve transkript")}
        </Button>
      )}
      {open && <ItemDetail id={id} batchId={batchId} item={item} />}
    </li>
  )
}

function ItemDetail({ id, batchId, item }: { id: string; batchId: string; item: BatchItem }) {
  const { t } = useTranslation()
  const transcript = useTranscript(batchId, item.id, true)
  return (
    <div id={id} className="flex flex-col gap-3 rounded-md bg-muted/40 p-3">
      {item.answers.length > 0 && (
        <dl className="flex flex-col gap-2">
          {item.answers.map((a) => (
            <div key={a.question}>
              <dt className="text-sm font-medium">{a.question}</dt>
              <dd className="text-sm">{a.answer}</dd>
            </div>
          ))}
        </dl>
      )}
      {item.truncated && (
        <p className="text-xs text-muted-foreground">
          {t("Kayıt uzun olduğu için analiz transkriptin başından yapıldı.")}
        </p>
      )}
      {transcript.isPending && <p className="text-sm text-muted-foreground">{t("Transkript yükleniyor…")}</p>}
      {transcript.isError && (
        <p role="alert" className="text-sm text-destructive">
          {errorMessage(transcript.error)}
        </p>
      )}
      {transcript.data &&
        (transcript.data.segments?.length ? (
          <ol className="flex flex-col gap-1">
            {transcript.data.segments.map((s) => (
              <li key={s.id} className="grid grid-cols-[auto_minmax(0,1fr)] gap-3 text-sm">
                <span className="font-mono text-xs text-muted-foreground tabular-nums">{clock(s.start)}</span>
                <span className="break-words">{s.text.trim()}</span>
              </li>
            ))}
          </ol>
        ) : (
          <p className="text-sm leading-relaxed break-words">{transcript.data.text || t("Konuşma algılanmadı.")}</p>
        ))}
    </div>
  )
}
