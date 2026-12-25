/** Araçlar sayfası (ARC): kurumun bağladığı sistemler, hazır sistemler ve kurum kuralları. */
import { getRouteApi, useNavigate } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"
import { z } from "zod"

import { PageHeader } from "@/components/shared/page-header"
import { useMe } from "@/features/auth/hooks/use-me"
import { McpPanel } from "@/features/mcp/components/mcp-panel"
import { can } from "@/lib/permissions"

/** Eski `/mcp` adresi de bu şemayla okunur. `account` ve `code` hesap bağlama dönüşüdür (ADR-072): yönlenirken
 * kaybolmasın diye burada; sonucu `useAccountLinkResult` gösterir ve sorgudan siler. */
export const searchSchema = z.object({
  tab: z.enum(["connections", "catalog", "rules"]).optional().catch(undefined),
  account: z.string().max(20).optional().catch(undefined),
  code: z.string().max(100).optional().catch(undefined),
})

const route = getRouteApi("/_app/tools")

export function ToolsPage() {
  const { t } = useTranslation()
  const { tab = "connections" } = route.useSearch()
  const navigate = useNavigate({ from: "/tools" })
  const me = useMe()
  return (
    <>
      <PageHeader
        title={t("Araçlar")}
        description={t("Asistanlarının yapabildiği her şey burada. Bir kez bağla, istediğin asistanda aç.")}
      />
      {can(me, "connections.manage") ? (
        <McpPanel tab={tab} onTab={(next) => navigate({ search: { tab: next }, replace: true })} />
      ) : (
        <p className="text-muted-foreground">{t("Araçları kurum yöneticisi yönetir.")}</p>
      )}
    </>
  )
}
