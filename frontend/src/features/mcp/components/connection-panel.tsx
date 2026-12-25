/** Bağlantının ayrıntı paneli: durum, erişim, işlemler, kullanan asistanlar (rota verir) ve bugünkü eylemler. */
import type { ReactNode } from "react"
import { useTranslation } from "react-i18next"

import {
  SidePanel,
  SidePanelDescription,
  SidePanelFooter,
  SidePanelHeader,
  SidePanelTitle,
} from "@/components/shared/side-panel"
import { StatusBadge } from "@/components/shared/status-badge"
import { ConnectionActions } from "@/features/mcp/components/connection-actions"
import { ConnectionState } from "@/features/mcp/components/connection-state"
import { HealthCheck } from "@/features/mcp/components/health-check"
import { OperationList } from "@/features/mcp/components/operation-list"
import { isActive } from "@/features/mcp/connection-health"
import { TOOL_TYPES, toolTypeOf } from "@/features/mcp/tool-type"
import type { McpConnection } from "@/features/mcp/types"
import { formatDate } from "@/lib/format"

export function ConnectionPanel({
  connection,
  usedBy,
  onClose,
}: {
  connection: McpConnection
  /** "Kullanan asistanlar" bölümü: asistan verisi başka özelliğin, rota birleştirir */
  usedBy: ReactNode
  onClose: () => void
}) {
  const { t } = useTranslation()
  return (
    <SidePanel
      plain
      open
      onOpenChange={(o) => !o && onClose()}
      className="gap-0 data-[side=right]:w-full data-[side=right]:sm:max-w-xl"
    >
      <SidePanelHeader className="border-b pr-12">
        <SidePanelTitle className="break-words">{connection.name}</SidePanelTitle>
        <SidePanelDescription className="break-words">
          {t(TOOL_TYPES[toolTypeOf(connection)])}
          {" · "}
          <span className="font-mono text-xs break-all" translate="no">
            {connection.url}
          </span>
        </SidePanelDescription>
      </SidePanelHeader>
      <div className="flex min-h-0 flex-1 flex-col gap-6 overflow-y-auto overscroll-contain p-4">
        <div className="flex flex-col gap-3">
          {isActive(connection) && <HealthCheck connection={connection} />}
          <div className="flex flex-wrap items-start gap-1.5 empty:hidden">
            {!isActive(connection) && <ConnectionState connection={connection} />}
            {connection.hosting === "cloud" && <StatusBadge tone="warning">{t("Bulut")}</StatusBadge>}
            {connection.identity_mode === "user" && <StatusBadge tone="neutral">{t("Kişisel hesap")}</StatusBadge>}
            {connection.identity_mode === "mixed" && <StatusBadge tone="neutral">{t("Karma hesap")}</StatusBadge>}
          </div>
          <Facts connection={connection} />
        </div>
        <OperationList connection={connection} />
        {usedBy}
      </div>
      <SidePanelFooter className="border-t">
        <ConnectionActions connection={connection} />
      </SidePanelFooter>
    </SidePanel>
  )
}

function Facts({ connection: c }: { connection: McpConnection }) {
  const { t } = useTranslation()
  const facts = [
    c.status === "rejected" && t("Gerekçe: {{note}}", { note: c.review_note ?? "—" }),
    c.status === "pending" &&
      (c.review_note
        ? t("Başvuru: {{date}} · {{note}}", { date: formatDate(c.created_at), note: c.review_note })
        : t("Başvuru: {{date}}", { date: formatDate(c.created_at) })),
    c.linked_users != null && t("{{count}} kişi kendi hesabını bağladı", { count: c.linked_users }),
    c.allowed_groups?.length
      ? t("Kullananlar: {{groups}}", { groups: c.allowed_groups.join(", ") })
      : t("Kullananlar: kurumdaki herkes"),
    c.context && t("Bağlam: {{context}}", { context: c.context }),
  ].filter((x): x is string => !!x)
  return (
    <ul className="flex flex-col gap-1 text-label text-muted-foreground">
      {facts.map((fact) => (
        <li key={fact} className="break-words whitespace-pre-line">
          {fact}
        </li>
      ))}
    </ul>
  )
}
