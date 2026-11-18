import { createFileRoute, useNavigate } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"
import { z } from "zod"

import { PageHeader } from "@/components/shared/page-header"
import { useMe } from "@/features/auth/hooks/use-me"
import { McpPanel } from "@/features/mcp/components/mcp-panel"
import { can } from "@/lib/permissions"

// Eski bağlantılar (?sekme=marketplace) bağlantılarıma düşer: ekleme artık "Bağlantı ekle" akışında
const searchSchema = z.object({ tab: z.enum(["connections", "catalog", "rules"]).optional().catch(undefined) })

export const Route = createFileRoute("/_app/mcp")({
  validateSearch: searchSchema,
  component: McpPage,
})

function McpPage() {
  const { t } = useTranslation()
  const { tab = "connections" } = Route.useSearch()
  const navigate = useNavigate({ from: Route.fullPath })
  const me = useMe()
  const canManage = can(me, "connections.manage")
  return (
    <>
      <PageHeader
        title={t("MCP bağlantıları")}
        description={t("İK, ERP, Jira gibi sistemlerini asistanlara bağla; sorulara canlı veriyle cevap versinler.")}
      />
      {canManage ? (
        <McpPanel tab={tab} onTab={(t) => navigate({ search: { tab: t }, replace: true })} />
      ) : (
        <p className="text-muted-foreground">{t("MCP bağlantılarını kurum yöneticisi yönetir.")}</p>
      )}
    </>
  )
}
