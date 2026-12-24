import { Link, createFileRoute } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"
import { ArrowLeftIcon } from "lucide-react"

import { PageHeader } from "@/components/shared/page-header"
import { TemplateCatalog } from "@/features/assistants/components/template-catalog"
import { useMe } from "@/features/auth/hooks/use-me"
import { useNetworkClosed } from "@/features/sandbox/hooks"
import { useDocumentTitle } from "@/hooks/use-document-title"
import { can } from "@/lib/permissions"

export const Route = createFileRoute("/_app/assistants/catalog")({
  component: CatalogPage,
})

function CatalogPage() {
  const { t } = useTranslation()
  useDocumentTitle(t("Katalog"))
  const me = useMe()
  const canManage = can(me, "studio.assistants.manage")
  const browser = !!me.features?.browser
  // Şablon hazırlığı: internet erişimi listesi yalnızca yöneticide okunur
  const networkClosed = useNetworkClosed(canManage && browser)
  const env = { browser, networkClosed, code: !!me.features?.code_exec }
  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-col gap-2">
        <Link
          to="/assistants"
          className="inline-flex w-fit items-center gap-1 text-label text-muted-foreground underline-offset-4 hover:underline"
        >
          <ArrowLeftIcon aria-hidden className="size-3.5" /> {t("Asistanlar")}
        </Link>
        <PageHeader
          title={t("Katalog")}
          description={t(
            "Hisar ekibinin hazırladığı, gerçek bir işi uçtan uca yapan asistanlar. Ayrıntı için karta tıkla; kendi dokümanlarını bağlayıp kullanmaya başla."
          )}
        />
      </div>
      <TemplateCatalog canManage={canManage} env={env} />
    </div>
  )
}
