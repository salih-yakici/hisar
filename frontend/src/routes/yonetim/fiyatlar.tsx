import { createFileRoute } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"

import { PageHeader } from "@/components/shared/page-header"
import { PricesPanel } from "@/features/ops/components/prices-panel"

export const Route = createFileRoute("/yonetim/fiyatlar")({ component: PricesPage })

function PricesPage() {
  const { t } = useTranslation()
  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title={t("Fiyatlar")}
        description={t(
          "Modellerin liste fiyatı. Kurumun ödediği = liste fiyatı × kurum indirimi (Kurumlar › kurum › Fiyat ve bütçe)."
        )}
      />
      <PricesPanel />
    </div>
  )
}
