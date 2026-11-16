import { createFileRoute } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"

import { PageHeader } from "@/components/shared/page-header"
import { useDocumentTitle } from "@/hooks/use-document-title"
import { WaitPhrasesPanel } from "@/features/ops/components/wait-phrases-panel"

export const Route = createFileRoute("/ops/wait-phrases")({ component: WaitPhrasesPage })

function WaitPhrasesPage() {
  const { t } = useTranslation()
  useDocumentTitle(t("Bekleme ifadeleri"))
  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title={t("Bekleme ifadeleri")}
        description={t("Asistan çalışırken kullanıcının gördüğü ve duyduğu kısa ifadelerin varsayılanları.")}
      />
      <WaitPhrasesPanel />
    </div>
  )
}
