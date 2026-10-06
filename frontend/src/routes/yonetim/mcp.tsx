import { createFileRoute } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"

import { PageHeader } from "@/components/shared/page-header"
import { McpPanel } from "@/features/ops/components/mcp-panel"

export const Route = createFileRoute("/yonetim/mcp")({ component: McpPage })

function McpPage() {
  const { t } = useTranslation()
  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title={t("MCP onayları")}
        description={t("Kurumların eklediği araç sunucuları. Adresi ve verinin nereye gittiğini kontrol et.")}
      />
      <McpPanel />
    </div>
  )
}
