/** Bağlantının durumu tek satırda: kurulum, operatör onayı, açık işlem var mı; kişisel hesapta kimin hesabıyla. */
import { useTranslation } from "react-i18next"

import { StatusBadge } from "@/components/shared/status-badge"
import { PROVISION, STATUS } from "@/features/mcp/connection-status"
import type { McpConnection } from "@/features/mcp/types"

export function ConnectionState({ connection }: { connection: McpConnection }) {
  const { t } = useTranslation()
  const ready = connection.provision_status === "ready"
  const state =
    connection.provision_status === "ready" ? STATUS[connection.status] : PROVISION[connection.provision_status]
  const none = !connection.enabled_tools.length && !connection.write_tools?.length
  const note =
    ready && connection.status === "approved"
      ? none
        ? t("Henüz araç açılmadı")
        : connection.identity_mode === "user"
          ? t("Kişisel hesapla çalışır")
          : null
      : null
  return (
    <span className="flex flex-col items-start gap-1">
      <StatusBadge tone={state.tone}>{t(state.label)}</StatusBadge>
      {note && <span className="text-xs text-muted-foreground">{note}</span>}
    </span>
  )
}
