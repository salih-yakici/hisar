import { Link } from "@tanstack/react-router"
import { TriangleAlertIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { useDependencyIssues } from "../hooks/use-assistants"

/** Panel (ADR-049): bağımlılığı bozulan asistanlar. Sorun yoksa hiç görünmez. */
export function AttentionCard() {
  const { t } = useTranslation()
  const issues = useDependencyIssues()
  const flagged = (issues.data ?? []).filter((x) => x.warnings > 0)
  if (flagged.length === 0) return null
  return (
    <section
      aria-labelledby="attention-title"
      className="flex flex-col gap-3 rounded-xl border border-warning/30 bg-card p-5 shadow-xs"
    >
      <h2 id="attention-title" className="flex items-center gap-2 text-base font-semibold">
        <TriangleAlertIcon aria-hidden className="size-4 text-warning" />
        {t("Dikkat isteyen asistanlar")}
      </h2>
      <p className="text-sm text-muted-foreground">
        {t("Bağlantı, araç, skill ya da alt asistan değişti; bu asistanlar eksik çalışabilir.")}
      </p>
      <ul className="flex flex-col">
        {flagged.map((x) => (
          <li key={x.assistant_id} className="flex items-center gap-3 border-b py-2.5 text-sm last:border-b-0">
            <Link
              to="/assistants/$assistantId"
              params={{ assistantId: x.assistant_id }}
              className="min-w-0 flex-1 truncate underline-offset-4 hover:underline"
            >
              {x.name}
            </Link>
            <span className="text-xs text-warning tabular-nums">{t("{{count}} uyarı", { count: x.warnings })}</span>
          </li>
        ))}
      </ul>
    </section>
  )
}
