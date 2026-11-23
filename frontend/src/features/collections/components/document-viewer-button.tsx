import { useState } from "react"
import { useTranslation } from "react-i18next"

import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { Button } from "@/components/ui/button"
import { SidePanel, SidePanelDescription, SidePanelHeader, SidePanelTitle } from "@/components/shared/side-panel"
import { formatNumber } from "@/lib/format"
import { translate } from "@/lib/i18n"
import { useDocumentContent } from "@/features/collections/hooks/use-collections"
import type { DocumentItem, DocumentSection } from "@/features/collections/types"

/** Ardışık aynı başlıklı parçalar tek bölümde: başlık bir kez, metinler alt alta. */
export function groupSections(sections: DocumentSection[]) {
  const groups: { heading: string[]; pages: (number | null)[]; texts: string[] }[] = []
  for (const s of sections) {
    const last = groups.at(-1)
    if (last && last.heading.join("\u0000") === s.heading_path.join("\u0000")) {
      last.texts.push(s.content)
      last.pages.push(s.page_from, s.page_to)
    } else {
      groups.push({ heading: s.heading_path, pages: [s.page_from, s.page_to], texts: [s.content] })
    }
  }
  return groups.map((g) => {
    const pages = g.pages.filter((p): p is number => p != null)
    const from = pages.length ? Math.min(...pages) : null
    const to = pages.length ? Math.max(...pages) : null
    return { heading: g.heading, from, to, texts: g.texts }
  })
}

const pageLabel = (from: number | null, to: number | null) =>
  from == null
    ? null
    : to != null && to !== from
      ? translate("s.{{from}}–{{to}}", { from, to })
      : translate("s.{{page}}", { page: from })

/**
 * Dokümanın indekslenmiş metni (aramanın ve asistanın gördüğü hâli), başlık ve sayfasıyla. Yalnızca hazır
 * dokümanda açılır; ham dosya indirilmez — veri tarayıcıya yalnızca okunacak kadar iner.
 */
export function DocumentViewerButton({ document: d }: { document: DocumentItem }) {
  const [open, setOpen] = useState(false)
  if (d.status !== "ready") {
    return (
      <span className="block truncate" title={d.filename}>
        {d.filename}
      </span>
    )
  }
  return (
    <>
      <Button
        variant="link"
        className="h-auto max-w-full justify-start truncate p-0 text-left font-normal text-foreground"
        title={d.filename}
        onClick={() => setOpen(true)}
      >
        <span className="truncate">{d.filename}</span>
      </Button>
      <SidePanel plain open={open} onOpenChange={setOpen} className="w-full gap-0 data-[side=right]:sm:max-w-2xl">
        {open && <DocumentViewer document={d} />}
      </SidePanel>
    </>
  )
}

function DocumentViewer({ document: d }: { document: DocumentItem }) {
  const query = useDocumentContent(d.id, d.version, true)
  const { t } = useTranslation()
  return (
    <>
      <SidePanelHeader className="border-b pr-12">
        <SidePanelTitle className="break-words">{d.filename}</SidePanelTitle>
        <SidePanelDescription>
          {t("İndekslenmiş metin — arama ve asistanlar bu hâlini görür.")}
          {d.page_count != null && " " + t("{{n}} sayfa.", { n: formatNumber(d.page_count), count: d.page_count })}
        </SidePanelDescription>
      </SidePanelHeader>
      <div className="min-h-0 flex-1 overflow-y-auto overscroll-contain p-4">
        {query.isPending ? (
          <LoadingSkeleton rows={8} />
        ) : query.isError ? (
          <ErrorState error={query.error} onRetry={() => void query.refetch()} />
        ) : query.data.sections.length === 0 ? (
          <EmptyState
            description={t(
              "Görebileceğin metin yok: doküman boş olabilir ya da bölümleri yalnızca belirli gruplara açık."
            )}
          />
        ) : (
          <article className="flex flex-col gap-6" aria-label={t("{{name}} içeriği", { name: d.filename })}>
            {groupSections(query.data.sections).map((g, i) => (
              <section key={i} className="flex flex-col gap-2">
                {(g.heading.length > 0 || g.from != null) && (
                  <header className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1">
                    {g.heading.length > 0 && (
                      <h3 className="text-sm font-semibold text-pretty">{g.heading.join(" › ")}</h3>
                    )}
                    {g.from != null && (
                      <span className="font-mono text-xs text-muted-foreground tabular-nums">
                        {pageLabel(g.from, g.to)}
                      </span>
                    )}
                  </header>
                )}
                {g.texts.map((t, j) => (
                  <p key={j} className="text-sm leading-relaxed break-words whitespace-pre-wrap text-foreground/90">
                    {t}
                  </p>
                ))}
              </section>
            ))}
            {query.data.truncated && (
              <p className="rounded-lg border bg-muted/40 p-3 text-xs text-muted-foreground">
                {t("Doküman çok uzun; ilk bölümler gösteriliyor.")}
              </p>
            )}
          </article>
        )}
      </div>
    </>
  )
}
