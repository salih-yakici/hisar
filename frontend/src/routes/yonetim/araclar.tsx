import { createFileRoute } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"

import { PageHeader } from "@/components/shared/page-header"
import { ToolsPanel } from "@/features/ops/components/tools-panel"

export const Route = createFileRoute("/yonetim/araclar")({ component: ToolsPage })

function ToolsPage() {
  const { t } = useTranslation()
  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title={t("Araçlar")}
        description={t(
          "Ayrıntıya inmek için platform bileşenleri. Her biri kendi girişini ister ve yalnızca sunucunun iç ağından açılır (VPN ya da SSH); konsol internete açık olsa da bu araçlar açık değildir."
        )}
      />
      <ToolsPanel />
    </div>
  )
}
