import { createFileRoute } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"

import { PageHeader } from "@/components/shared/page-header"
import { BatchesPanel } from "@/features/voice/components/batches-panel"

export const Route = createFileRoute("/_app/voice_/batches/")({ component: BatchesPage })

function BatchesPage() {
  const { t } = useTranslation()
  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title={t("Toplu transkripsiyon")}
        description={t("Kayıtları toplu yükle: yazıya dökülür, özetlenir, duygusu ve konuları çıkarılır.")}
      />
      <BatchesPanel />
    </div>
  )
}
