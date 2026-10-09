import { useState } from "react"
import { CheckIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { GridToolbar, matches } from "@/components/shared/grid-toolbar"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { ProgressMeter } from "@/components/shared/progress-meter"
import { AssistantArt } from "@/components/shared/assistant-art"
import { GlassBadge, VisualCard } from "@/components/shared/visual-card"
import { Link } from "@tanstack/react-router"

import { Button } from "@/components/ui/button"
import { compareText, formatDate } from "@/lib/format"
import { k } from "@/lib/i18n"
import { useCatalog } from "../hooks/use-assistants"
import { TOOLS } from "../tools"
import type { Template } from "../types"
import { ForkDialog } from "./fork-dialog"

const toolLabel = (name: string) => TOOLS.find((x) => x.name === name)?.label ?? name

type SortKey = "name" | "evaluated"
const SORTS = [
  { value: "name", label: k("Ada göre") },
  { value: "evaluated", label: k("Önce değerlendirilenler") },
] as const

/** Katalog (docs/10): görsel şablon kartları — rozet, uygun dokümanlar, örnek sorular, değerlendirme, "Kullan". */
export function CatalogGrid({ canManage }: { canManage: boolean }) {
  const { t } = useTranslation()
  const catalog = useCatalog()
  const [chosen, setChosen] = useState<Template | null>(null)
  const [query, setQuery] = useState("")
  const [sort, setSort] = useState<SortKey>("name")
  if (catalog.isPending) return <LoadingSkeleton rows={3} />
  if (catalog.isError) return <ErrorState error={catalog.error} onRetry={() => catalog.refetch()} />
  const shown = catalog.data
    .filter((x) => matches(query, x.name, x.description, ...x.document_types))
    .sort((a, b) =>
      sort === "evaluated"
        ? Number(!!b.evaluation) - Number(!!a.evaluation) || compareText(a.name, b.name)
        : compareText(a.name, b.name)
    )
  return (
    <>
      <GridToolbar
        count={shown.length}
        noun={t("şablon", { count: shown.length })}
        query={query}
        onQuery={setQuery}
        sort={sort}
        onSort={setSort}
        sorts={SORTS}
        searchLabel={t("Şablonlarda ara…")}
      />
      {shown.length === 0 ? (
        <EmptyState description={t("“{{query}}” ile eşleşen şablon yok.", { query })} />
      ) : (
        <ul className="grid gap-5 md:grid-cols-2 xl:grid-cols-3">
          {shown.map((tpl) => (
            <li key={tpl.slug} className="flex">
              <VisualCard
                className="flex-1"
                seed={`sablon-${tpl.slug}`}
                art={<AssistantArt seed={`sablon-${tpl.slug}`} />}
                badge={
                  tpl.verified ? (
                    <GlassBadge tone="success">
                      <CheckIcon aria-hidden className="size-3" /> {t("Doğrulanmış")}
                    </GlassBadge>
                  ) : (
                    <GlassBadge>{t("Önizleme")}</GlassBadge>
                  )
                }
                code={`${tpl.slug} · v${tpl.version}`}
                title={tpl.name}
              >
                <p className="text-sm text-muted-foreground">{tpl.description}</p>
                {tpl.evaluation ? (
                  <ProgressMeter
                    label={t("Değerlendirme")}
                    value={tpl.evaluation.passed}
                    max={tpl.evaluation.total}
                    detail={t("{{passed}}/{{total}} senaryo · {{date}}", {
                      passed: tpl.evaluation.passed,
                      total: tpl.evaluation.total,
                      date: formatDate(tpl.evaluation.date),
                    })}
                  />
                ) : (
                  <p className="text-xs text-muted-foreground">{t("Henüz değerlendirme setinden geçmedi.")}</p>
                )}
                <div className="border-t" />
                <dl className="grid grid-cols-2 gap-3 text-[13px]">
                  <div>
                    <dt className="text-xs text-muted-foreground">{t("Uygun dokümanlar")}</dt>
                    <dd className="line-clamp-2">{tpl.document_types.join(", ") || "—"}</dd>
                  </div>
                  <div>
                    <dt className="text-xs text-muted-foreground">{t("Yetenekler")}</dt>
                    <dd className="line-clamp-2">{tpl.definition.tools.map((n) => t(toolLabel(n))).join(", ")}</dd>
                  </div>
                </dl>
                {tpl.example_questions.length > 0 && (
                  <ul className="flex flex-col gap-1 text-[13px] text-muted-foreground">
                    {tpl.example_questions.map((q) => (
                      <li key={q} className="truncate">
                        “{q}”
                      </li>
                    ))}
                  </ul>
                )}
                <div className="mt-auto pt-1">
                  {canManage ? (
                    <div className="flex flex-wrap gap-2">
                      <Button
                        onClick={() => setChosen(tpl)}
                        aria-label={t("{{name}} şablonunu kullan", { name: tpl.name })}
                      >
                        {t("Kullan")}
                      </Button>
                      <Button asChild variant="outline">
                        <Link
                          to="/asistanlar/yeni"
                          search={{ sablon: tpl.slug }}
                          aria-label={t("{{name}} şablonunu özelleştirerek oluştur", { name: tpl.name })}
                        >
                          {t("Özelleştir")}
                        </Link>
                      </Button>
                    </div>
                  ) : (
                    <p className="text-xs text-muted-foreground">{t("Asistanı kurum yöneticisi oluşturur.")}</p>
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
