import { createFileRoute } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"

import { PageHeader } from "@/components/shared/page-header"
import { Cockpit } from "@/features/ops/components/cockpit"
import { useDocumentTitle } from "@/hooks/use-document-title"

export const Route = createFileRoute("/ops/overview")({ component: OverviewPage })

/** Operatörün girişi: platformun tek bakışta durumu (kokpit). */
function OverviewPage() {
  const { t } = useTranslation()
  useDocumentTitle(t("Kokpit"))
  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title={t("Kokpit")}
        description={t("Bekleyen onaylar, son 30 günün özeti, kurumların canlı kapasitesi ve sağlığı tek ekranda.")}
      />
      <Cockpit />
    </div>
  )
}
