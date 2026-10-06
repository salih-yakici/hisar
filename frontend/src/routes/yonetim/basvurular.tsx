import { createFileRoute } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"

import { PageHeader } from "@/components/shared/page-header"
import { ApplicationsPanel } from "@/features/ops/components/applications-panel"

export const Route = createFileRoute("/yonetim/basvurular")({ component: ApplicationsPage })

function ApplicationsPage() {
  const { t } = useTranslation()
  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title={t("Başvurular")}
        description={t("Onay bekleyen kurumlar. Kurum adını, kısa adı ve başvuranın alan adını birlikte kontrol et.")}
      />
      <ApplicationsPanel />
    </div>
  )
}
