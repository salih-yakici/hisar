import { useId, useMemo, useState, type FormEvent } from "react"
import { SearchIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { formatNumber } from "@/lib/format"
import { translate } from "@/lib/i18n"
import { highlight, queryPrefixes } from "../highlight"
import { useSearchCollection } from "../hooks/use-collections"
import type { SearchChunk } from "../types"

const QUERY_MAX = 500

/**
 * Arama denemesi (1.4): asistanın bu koleksiyondan hangi parçaları bulacağını kaynağıyla gösterir.
 * Sıra rag-service'in hibrit aramasından gelir; skor gösterilmez (mutlak güven değeri değil, docs/03).
 */
export function SearchPanel({ collectionId, readyCount }: { collectionId: string; readyCount: number }) {
  const search = useSearchCollection()
  const { t } = useTranslation()
  const [query, setQuery] = useState("")
  const [asked, setAsked] = useState("")
  const inputId = useId()
  const hintId = useId()

  function run(text: string) {
    const q = text.trim()
    if (!q) return
    setAsked(q)
    search.mutate({ collectionId, query: q })
  }

  function onSubmit(e: FormEvent) {
    e.preventDefault()
    run(query)
  }

  if (readyCount === 0) {
    return (
      <EmptyState
        description={t("Arama, işlenmiş dokümanlarda yapılır. Bir doküman hazır olduğunda buradan deneyebilirsin.")}
      />
    )
  }

  return (
    <section aria-label={t("Arama dene")} className="flex flex-col gap-4">
      <form onSubmit={onSubmit} role="search" className="flex flex-col gap-2">
        <label htmlFor={inputId} className="text-sm font-medium">
          {t("Bir soru sor")}
        </label>
        <div className="flex flex-col gap-2 sm:flex-row">
          <Input
            id={inputId}
            type="search"
            value={query}
            maxLength={QUERY_MAX}
            onChange={(e) => setQuery(e.target.value)}
            placeholder={t("ör. Yıllık izin kaç gün?")}
            aria-describedby={hintId}
            autoComplete="off"
            enterKeyHint="search"
            className="sm:flex-1"
          />
          <Button type="submit" disabled={search.isPending || !query.trim()}>
            <SearchIcon aria-hidden />
            {search.isPending ? t("Aranıyor…") : t("Ara")}
          </Button>
        </div>
        <p id={hintId} className="text-[13px] text-muted-foreground">
          {t("Asistan bu koleksiyondan yanıt verirken bu parçaları kaynak olarak kullanır.")}
        </p>
      </form>

      {search.isPending ? (
        <LoadingSkeleton rows={3} />
      ) : search.isError ? (
        <ErrorState error={search.error} onRetry={() => run(asked)} />
      ) : search.isSuccess ? (
        <Results chunks={search.data.chunks} asked={asked} />
      ) : null}
    </section>
  )
}

function Results({ chunks, asked }: { chunks: SearchChunk[]; asked: string }) {
  const prefixes = useMemo(() => queryPrefixes(asked), [asked])
  const { t } = useTranslation()
  if (!chunks.length) {
    return (
      <EmptyState
        description={t(
          "“{{query}}” için eşleşen parça bulunamadı. Farklı kelimelerle dene; asistan da bu soruya dokümandan yanıt veremez.",
          { query: asked }
        )}
      />
    )
  }
  return (
    <div className="flex flex-col gap-3">
      <p aria-live="polite" className="text-[13px] text-muted-foreground tabular-nums">
        {t("{{n}} parça bulundu · en ilgili üstte", { n: formatNumber(chunks.length), count: chunks.length })}
      </p>
      <ol className="flex flex-col gap-3">
        {chunks.map((chunk, n) => (
          <ResultCard key={`${chunk.document_id}-${n}`} chunk={chunk} rank={n + 1} prefixes={prefixes} />
        ))}
      </ol>
    </div>
  )
}

const CLAMP_CHARS = 420

function ResultCard({ chunk, rank, prefixes }: { chunk: SearchChunk; rank: number; prefixes: string[] }) {
  const [expanded, setExpanded] = useState(false)
  const long = chunk.content.length > CLAMP_CHARS
  const shown = long && !expanded ? `${chunk.content.slice(0, CLAMP_CHARS).trimEnd()}…` : chunk.content
  const contentId = useId()
  const { t } = useTranslation()
  return (
    <li className="flex gap-3 rounded-lg border bg-card p-4">
      <span aria-hidden className="w-5 shrink-0 pt-px text-right text-[13px] text-muted-foreground tabular-nums">
        {rank}
      </span>
      <div className="flex min-w-0 flex-1 flex-col gap-2">
        <p className="flex min-w-0 flex-wrap items-baseline gap-x-1.5 text-[13px] text-muted-foreground">
          <span className="sr-only">{t("{{rank}}. sonuç, kaynak:", { rank })}</span>
          <span className="truncate font-medium text-foreground" title={chunk.filename}>
            {chunk.filename}
          </span>
          {chunk.heading_path.length > 0 && (
            <span className="min-w-0 break-words">· {chunk.heading_path.join(" › ")}</span>
          )}
          {chunk.page_from != null && <span className="tabular-nums">· {pageLabel(chunk)}</span>}
        </p>
        <p id={contentId} className="text-sm leading-relaxed break-words whitespace-pre-line">
          {highlight(shown, prefixes).map((s, i) =>
            s.match ? (
              <mark key={i} className="rounded-sm bg-accent-soft px-0.5 text-foreground">
                {s.text}
              </mark>
            ) : (
              s.text
            )
          )}
        </p>
        {long && (
          <Button
            variant="link"
            size="sm"
            className="h-auto w-fit p-0 text-[13px]"
            aria-expanded={expanded}
            aria-controls={contentId}
            onClick={() => setExpanded((v) => !v)}
          >
            {expanded ? t("Daha az göster") : t("Tamamını göster")}
          </Button>
        )}
      </div>
    </li>
  )
}

function pageLabel(chunk: SearchChunk): string {
  const from = chunk.page_from as number
  return chunk.page_to != null && chunk.page_to !== from
    ? translate("s.{{from}}–{{to}}", { from, to: chunk.page_to })
    : translate("s.{{page}}", { page: from })
}
