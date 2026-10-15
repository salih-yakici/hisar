import { useTranslation } from "react-i18next"

import { StatusBadge } from "@/components/shared/status-badge"
import { formatDateTime } from "@/lib/format"
import type { AssistantInsights } from "../api"

/**
 * En çok sorulan konular (ADR-033): kişi değil konu. Yalnızca en az k farklı kişinin sorduğu konular; başlık
 * konunun maskeli temsilci sorusu. "Bulamadım" sayısı doküman eksiğini gösterir.
 */
export function QuestionTopics({
  insights,
  minPeople,
  enable,
}: {
  insights: AssistantInsights
  minPeople: number
  enable?: React.ReactNode
}) {
  const { t } = useTranslation()
  return (
    <section className="flex flex-col gap-3 rounded-xl border bg-card p-5 shadow-xs">
      <div className="flex flex-col gap-1">
        <h3 className="text-base font-semibold">{t("En çok sorulan konular")}</h3>
        <p className="text-[13px] text-muted-foreground">
          {t(
            "Kimin sorduğu gösterilmez; yalnızca en az {{k}} farklı kişinin sorduğu konular görünür. Sorular kişisel veriler maskelenerek kısa süre tutulur.",
            { k: minPeople }
          )}
        </p>
      </div>
      {!insights.topics_enabled ? (
        <div className="flex flex-col items-start gap-3">
          <p className="text-sm text-muted-foreground">
            {t("Kurumunda soru konuları kapalı. Kurum sahibi açınca konular her gece hesaplanır.")}
          </p>
          {enable}
        </div>
      ) : insights.topics.length === 0 ? (
        <p className="text-sm text-muted-foreground">
          {t("Henüz yeterli soru yok. Konular her gece hesaplanır; bir konu en az {{k}} kişi sorunca görünür.", {
            k: minPeople,
          })}
        </p>
      ) : (
        <>
          <ol className="flex flex-col divide-y">
            {insights.topics.map((topic, i) => (
              <li key={i} className="flex flex-col gap-1 py-2.5 sm:flex-row sm:items-center sm:gap-4">
                <span className="min-w-0 flex-1 text-sm">{topic.label}</span>
                <span className="flex shrink-0 items-center gap-2 text-[13px] text-muted-foreground tabular-nums">
                  {t("{{people}} kişi · {{questions}} soru", { people: topic.people, questions: topic.questions })}
                  {topic.not_found > 0 && (
                    <StatusBadge tone="warning">{t("{{count}} kez bulamadı", { count: topic.not_found })}</StatusBadge>
                  )}
                </span>
              </li>
            ))}
          </ol>
          {insights.topics_computed_at && (
            <p className="text-xs text-muted-foreground">
              {t("Son hesaplama: {{when}}", { when: formatDateTime(insights.topics_computed_at) })}
            </p>
          )}
        </>
      )}
    </section>
  )
}
