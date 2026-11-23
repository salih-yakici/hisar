import { createFileRoute } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"

import { PageHeader } from "@/components/shared/page-header"
import { NativeSelect } from "@/components/ui/native-select"
import { AssistantHealthOverview, HEALTH_PERIODS } from "@/features/ops/components/assistant-health-overview"
import { z } from "zod"

const DAYS = HEALTH_PERIODS.map((p) => p.days) as readonly number[]

export const Route = createFileRoute("/ops/assistant-health")({
  validateSearch: z.object({
    days: z.coerce
      .number()
      .refine((d) => DAYS.includes(d))
      .optional()
      .catch(undefined),
  }),
  component: AssistantHealthPage,
})

function AssistantHealthPage() {
  const { t } = useTranslation()
  const { days: selected } = Route.useSearch()
  const navigate = Route.useNavigate()
  const days = selected ?? 1
  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title={t("Asistan sağlığı")}
        description={t(
          "Tüm kurumların asistanları: hata, yavaşlık ve bulamadım oranı. Alarm gelince hangi kurum olduğu burada."
        )}
        actions={
          <NativeSelect
            aria-label={t("Dönem")}
            value={String(days)}
            onChange={(e) => void navigate({ search: { days: Number(e.target.value) } })}
          >
            {HEALTH_PERIODS.map((p) => (
              <option key={p.days} value={p.days}>
                {t(p.label)}
              </option>
            ))}
          </NativeSelect>
        }
      />
      <AssistantHealthOverview days={days} />
    </div>
  )
}
