import { Link, createFileRoute } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"

import { PageHeader } from "@/components/shared/page-header"
import { Button } from "@/components/ui/button"
import { TemplatesPanel } from "@/features/ops/components/templates-panel"

export const Route = createFileRoute("/yonetim/sablonlar/")({ component: TemplatesPage })

function TemplatesPage() {
  const { t } = useTranslation()
  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title={t("Şablonlar")}
        description={t(
          "Kurumların kataloğuna şablon yayımla: bütün kurumlara ya da seçtiklerine. Yerleşik şablonlar depodan gelir, burada yalnızca görünür."
        )}
        actions={
          <Button asChild>
            <Link to="/yonetim/sablonlar/yeni">{t("Yeni şablon")}</Link>
          </Button>
        }
      />
      <TemplatesPanel />
    </div>
  )
}
