/** Bağlantının durumu tek satırda: kurulum ve operatör onayı; kullanılan bağlantıda sağlığı. */
import { useTranslation } from "react-i18next"

import { StatusBadge } from "@/components/shared/status-badge"
import { HealthBadge } from "@/features/mcp/components/health-badge"
import { isActive } from "@/features/mcp/connection-health"
import { PROVISION, STATUS } from "@/features/mcp/connection-status"
import type { McpConnection } from "@/features/mcp/types"

export function ConnectionState({ connection }: { connection: McpConnection }) {
  const { t } = useTranslation()
  if (connection.provision_status !== "ready" || !isActive(connection)) {
    const state =
      connection.provision_status === "ready" ? STATUS[connection.status] : PROVISION[connection.provision_status]
    return <StatusBadge tone={state.tone}>{t(state.label)}</StatusBadge>
  }
  if (connection.operation_count === 0) return <StatusBadge tone="neutral">{t("Uç yok")}</StatusBadge>
  const none = !connection.enabled_tools.length && !connection.write_tools?.length
  return (
    <span className="flex flex-col items-start gap-1">
      {connection.identity_mode === "user" ? (
        <StatusBadge tone="neutral">{t("Kişisel hesapla çalışır")}</StatusBadge>
      ) : connection.health ? (
        <HealthBadge health={connection.health} measured />
      ) : (
        <StatusBadge tone={STATUS.approved.tone}>{t(STATUS.approved.label)}</StatusBadge>
      )}
      {none && <span className="text-xs text-muted-foreground">{t("Henüz araç açılmadı")}</span>}
    </span>
  )
}
