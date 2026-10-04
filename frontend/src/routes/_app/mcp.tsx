import { createFileRoute, useNavigate } from "@tanstack/react-router"
import { z } from "zod"

import { PageHeader } from "@/components/shared/page-header"
import { useMe } from "@/features/auth/hooks/use-me"
import { McpPanel } from "@/features/mcp/components/mcp-panel"

const searchSchema = z.object({ sekme: z.enum(["marketplace", "baglantilar"]).optional().catch(undefined) })

export const Route = createFileRoute("/_app/mcp")({
  validateSearch: searchSchema,
  component: McpPage,
})

function McpPage() {
  const { sekme = "marketplace" } = Route.useSearch()
  const navigate = useNavigate({ from: Route.fullPath })
  const me = useMe()
  const canManage = me.role === "owner" || me.role === "admin"
  return (
    <>
      <PageHeader
        title="MCP bağlantıları"
        description="İK, ERP, Jira gibi sistemlerini asistanlara bağla; sorulara canlı veriyle cevap versinler."
      />
      {canManage ? (
        <McpPanel tab={sekme} onTab={(t) => navigate({ search: { sekme: t }, replace: true })} />
      ) : (
        <p className="text-muted-foreground">MCP bağlantılarını kurum yöneticisi yönetir.</p>
      )}
    </>
  )
}
