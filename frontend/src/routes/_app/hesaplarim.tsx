import { createFileRoute } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"

import { PageHeader } from "@/components/shared/page-header"
import { MyLinks } from "@/features/mcp/components/my-links"
import { useDocumentTitle } from "@/hooks/use-document-title"

export const Route = createFileRoute("/_app/hesaplarim")({ component: MyLinksPage })

/** Bağlı hesaplarım (ADR-072): her kullanıcı kendi bağlı sistem hesaplarını görür, bağlar, kaldırır. */
function MyLinksPage() {
  const { t } = useTranslation()
  useDocumentTitle(t("Bağlı hesaplarım"))
  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title={t("Bağlı hesaplarım")}
        description={t(
          "Bazı sistemlerde asistan işlemleri senin hesabınla ve senin yetkinle yapar. Hesabını bir kez bağlarsın; istediğinde kaldırabilirsin. Parolan ve belirtecin Hisar'da görünmez."
        )}
      />
      <MyLinks />
    </div>
  )
}
