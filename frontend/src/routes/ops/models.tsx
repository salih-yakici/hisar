import { createFileRoute } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"

import { PageHeader } from "@/components/shared/page-header"
import { ModelsPanel } from "@/features/ops/components/models-panel"

export const Route = createFileRoute("/ops/models")({ component: ModelsPage })

function ModelsPage() {
  const { t } = useTranslation()
  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title={t("Modeller")}
        description={t(
          "Model kataloğu: etkin, beklemede ve emekli modeller. Salt okunur; durum infra/models.toml'da kısa plan ve kapıyla değişir."
        )}
      />
      <ModelsPanel />
    </div>
  )
}
