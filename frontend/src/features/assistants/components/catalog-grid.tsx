import { useState } from "react"
import { CheckIcon } from "lucide-react"

import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { GridToolbar, matches } from "@/components/shared/grid-toolbar"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { ProgressMeter } from "@/components/shared/progress-meter"
import { GlassBadge, VisualCard } from "@/components/shared/visual-card"
import { Link } from "@tanstack/react-router"

import { Button } from "@/components/ui/button"
import { formatDate } from "@/lib/format"
import { useCatalog } from "../hooks/use-assistants"
import { TOOLS } from "../tools"
import type { Template } from "../types"
import { ForkDialog } from "./fork-dialog"

const toolLabel = (name: string) => TOOLS.find((t) => t.name === name)?.label ?? name

type SortKey = "name" | "evaluated"
const SORTS = [
  { value: "name", label: "Ada göre" },
  { value: "evaluated", label: "Önce değerlendirilenler" },
] as const

/** Katalog (docs/10): görsel şablon kartları — rozet, uygun dokümanlar, örnek sorular, değerlendirme, "Kullan". */
export function CatalogGrid({ canManage }: { canManage: boolean }) {
  const catalog = useCatalog()
  const [chosen, setChosen] = useState<Template | null>(null)
  const [query, setQuery] = useState("")
  const [sort, setSort] = useState<SortKey>("name")
  if (catalog.isPending) return <LoadingSkeleton rows={3} />
  if (catalog.isError) return <ErrorState error={catalog.error} onRetry={() => catalog.refetch()} />
  const shown = catalog.data
    .filter((t) => matches(query, t.name, t.description, ...t.document_types))
    .sort((a, b) =>
      sort === "evaluated"
        ? Number(!!b.evaluation) - Number(!!a.evaluation) || a.name.localeCompare(b.name, "tr")
        : a.name.localeCompare(b.name, "tr")
    )
  return (
    <>
      <GridToolbar
        count={shown.length}
        noun="şablon"
        query={query}
        onQuery={setQuery}
        sort={sort}
        onSort={setSort}
        sorts={SORTS}
        searchLabel="Şablonlarda ara…"
      />
      {shown.length === 0 ? (
        <EmptyState description={`“${query}” ile eşleşen şablon yok.`} />
      ) : (
        <ul className="grid gap-5 md:grid-cols-2 xl:grid-cols-3">
          {shown.map((t) => (
            <li key={t.slug} className="flex">
              <VisualCard
                className="flex-1"
                seed={`sablon-${t.slug}`}
                badge={
                  t.verified ? (
                    <GlassBadge tone="success">
                      <CheckIcon aria-hidden className="size-3" /> Doğrulanmış
                    </GlassBadge>
                  ) : (
                    <GlassBadge>Önizleme</GlassBadge>
                  )
                }
                code={`${t.slug} · v${t.version}`}
                title={t.name}
              >
                <p className="text-sm text-muted-foreground">{t.description}</p>
                {t.evaluation ? (
                  <ProgressMeter
                    label="Değerlendirme"
                    value={t.evaluation.passed}
                    max={t.evaluation.total}
                    detail={`${t.evaluation.passed}/${t.evaluation.total} senaryo · ${formatDate(t.evaluation.date)}`}
                  />
                ) : (
                  <p className="text-xs text-muted-foreground">Henüz değerlendirme setinden geçmedi.</p>
                )}
                <div className="border-t" />
                <dl className="grid grid-cols-2 gap-3 text-[13px]">
                  <div>
                    <dt className="text-xs text-muted-foreground">Uygun dokümanlar</dt>
                    <dd className="line-clamp-2">{t.document_types.join(", ") || "—"}</dd>
                  </div>
                  <div>
                    <dt className="text-xs text-muted-foreground">Yetenekler</dt>
                    <dd className="line-clamp-2">{t.definition.tools.map(toolLabel).join(", ")}</dd>
                  </div>
                </dl>
                {t.example_questions.length > 0 && (
                  <ul className="flex flex-col gap-1 text-[13px] text-muted-foreground">
                    {t.example_questions.map((q) => (
                      <li key={q} className="truncate">
                        “{q}”
                      </li>
                    ))}
                  </ul>
                )}
                <div className="mt-auto pt-1">
                  {canManage ? (
                    <div className="flex flex-wrap gap-2">
                      <Button onClick={() => setChosen(t)} aria-label={`${t.name} şablonunu kullan`}>
                        Kullan
                      </Button>
                      <Button asChild variant="outline">
                        <Link
                          to="/asistanlar/yeni"
                          search={{ sablon: t.slug }}
                          aria-label={`${t.name} şablonunu özelleştirerek oluştur`}
                        >
                          Özelleştir
                        </Link>
                      </Button>
                    </div>
                  ) : (
                    <p className="text-xs text-muted-foreground">Asistanı kurum yöneticisi oluşturur.</p>
                  )}
                </div>
              </VisualCard>
            </li>
          ))}
        </ul>
      )}
      <ForkDialog template={chosen} onOpenChange={(o) => !o && setChosen(null)} />
    </>
  )
}
