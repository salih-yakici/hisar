import type { ReactNode } from "react"
import { useTranslation } from "react-i18next"

import { AssistantArt } from "@/components/shared/assistant-art"
import { StatusBadge } from "@/components/shared/status-badge"
import { formatDate } from "@/lib/format"
import { isNewTemplate } from "../templates"
import { TOOLS } from "../tools"
import type { Template } from "../types"

const toolLabel = (name: string) => TOOLS.find((x) => x.name === name)?.label ?? name

/** Katalog kartı önizlemesi; operatör konsolu da taslağı bununla gösterir (SK, rotadan). */
export function TemplatePreview({ template: tpl, actions }: { template: Template; actions?: ReactNode }) {
  const { t } = useTranslation()
  const tools = tpl.definition.tools.map((x) => t(toolLabel(x)))
  return (
    <article
      aria-label={t("{{name}} önizlemesi", { name: tpl.name })}
      className="flex flex-col overflow-hidden rounded-xl border bg-card shadow-xs"
    >
      <span className="h-20">
        <AssistantArt seed={`template-${tpl.slug}`} />
      </span>
      <div className="flex flex-col gap-4 p-5">
        <div className="flex flex-col gap-1.5">
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="text-card-title font-semibold">{tpl.name}</h3>
            <StatusBadge tone={tpl.verified ? "success" : "neutral"}>
              {tpl.verified ? t("Doğrulanmış") : t("Önizleme")}
            </StatusBadge>
            {isNewTemplate(tpl) && <StatusBadge tone="success">{t("Yeni")}</StatusBadge>}
            <StatusBadge tone="neutral">{tpl.category}</StatusBadge>
          </div>
          <p className="text-sm text-muted-foreground">{tpl.description}</p>
        </div>
        <dl className="grid gap-3 text-label sm:grid-cols-[9rem_minmax(0,1fr)]">
          {tools.length > 0 && (
            <>
              <dt className="text-muted-foreground">{t("Araçlar")}</dt>
              <dd>{tools.join(", ")}</dd>
            </>
          )}
          {tpl.document_types.length > 0 && (
            <>
              <dt className="text-muted-foreground">{t("Uygun dokümanlar")}</dt>
              <dd>{tpl.document_types.join(", ")}</dd>
            </>
          )}
          {tpl.evaluation && (
            <>
              <dt className="text-muted-foreground">{t("Değerlendirme")}</dt>
              <dd>
                {t("{{passed}}/{{total}} senaryo · {{date}}", {
                  passed: tpl.evaluation.passed,
                  total: tpl.evaluation.total,
                  date: formatDate(tpl.evaluation.date),
                })}
              </dd>
            </>
          )}
        </dl>
        {tpl.example_questions.length > 0 && (
          <div className="flex flex-col gap-1.5">
            <span className="text-label text-muted-foreground">{t("Örnek sorular")}</span>
            <ul className="flex flex-col gap-1">
              {tpl.example_questions.slice(0, 4).map((q) => (
                <li key={q} className="rounded-md bg-secondary/60 px-2.5 py-1.5 text-label">
                  “{q}”
                </li>
              ))}
            </ul>
          </div>
        )}
        {actions}
      </div>
    </article>
  )
}
