/** Sağlık rozeti; `measured`: ne zaman ve ne kadar sürede ölçüldüğü altında. */
import { useTranslation } from "react-i18next"

import { StatusBadge } from "@/components/shared/status-badge"
import { HEALTH, type Health, measuredText } from "@/features/mcp/connection-health"

export function HealthBadge({ health, measured = false }: { health: Health; measured?: boolean }) {
  const { t } = useTranslation()
  const state = HEALTH[health.status]
  const text = measured ? measuredText(health) : null
  return (
    <span className="flex flex-col items-start gap-1">
      <StatusBadge tone={state.tone}>{t(state.label)}</StatusBadge>
      {text && <span className="text-xs text-muted-foreground tabular-nums">{text}</span>}
    </span>
  )
}
