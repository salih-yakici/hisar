import { useState } from "react"

import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { Button } from "@/components/ui/button"
import { formatDate } from "@/lib/format"
import { TOOLS } from "../tools"
import { useCatalog } from "../hooks/use-assistants"
import type { Template } from "../types"
import { TemplateBadge } from "./assistant-badge"
import { ForkDialog } from "./fork-dialog"

const toolLabel = (name: string) => TOOLS.find((t) => t.name === name)?.label ?? name

/** Şablon kartları (docs/10 › Katalog): ad, açıklama, doküman tipleri, örnek sorular, rozet, "Kullan". */
export function CatalogGrid({ canManage }: { canManage: boolean }) {
  const catalog = useCatalog()
  const [chosen, setChosen] = useState<Template | null>(null)
  if (catalog.isPending) return <LoadingSkeleton rows={3} />
  if (catalog.isError) return <ErrorState error={catalog.error} onRetry={() => catalog.refetch()} />
  return (
    <>
      <ul className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {catalog.data.map((t) => (
          <li key={t.slug} className="flex flex-col gap-3 rounded-lg border bg-card p-5">
            <div className="flex items-start justify-between gap-3">
              <h2 className="text-[15px] font-medium">{t.name}</h2>
              <TemplateBadge verified={t.verified} />
            </div>
            <p className="text-sm text-muted-foreground">{t.description}</p>
            {t.document_types.length > 0 && (
              <p className="text-[13px] text-muted-foreground">
                <span className="text-foreground">Uygun dokümanlar:</span> {t.document_types.join(", ")}
              </p>
            )}
            {t.example_questions.length > 0 && (
              <ul className="flex flex-col gap-1 text-[13px] text-muted-foreground">
                {t.example_questions.map((q) => (
                  <li key={q}>“{q}”</li>
                ))}
              </ul>
            )}
            <p className="text-xs text-muted-foreground">Araçlar: {t.definition.tools.map(toolLabel).join(", ")}</p>
            <p className="text-xs text-muted-foreground tabular-nums">
              {t.evaluation
                ? `Değerlendirme: ${t.evaluation.passed}/${t.evaluation.total} senaryo · ${formatDate(t.evaluation.date)}`
                : "Henüz değerlendirme setinden geçmedi."}
            </p>
            <div className="mt-auto pt-1">
              {canManage ? (
                <Button onClick={() => setChosen(t)} aria-label={`${t.name} şablonunu kullan`}>
                  Kullan
                </Button>
              ) : (
                <p className="text-xs text-muted-foreground">Asistanı kurum yöneticisi oluşturur.</p>
              )}
            </div>
          </li>
        ))}
      </ul>
      <ForkDialog template={chosen} onOpenChange={(o) => !o && setChosen(null)} />
    </>
  )
}
