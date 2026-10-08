import { createFileRoute } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"

import { EmptyState } from "@/components/shared/empty-state"
import { PageHeader } from "@/components/shared/page-header"
import { useMe } from "@/features/auth/hooks/use-me"
import { SsoWizard } from "@/features/tenant/components/sso-wizard"
import { useDocumentTitle } from "@/hooks/use-document-title"

export const Route = createFileRoute("/_app/kurumsal-giris")({ component: SsoPage })

/** Kurumsal giriş (SSO, ADR-034): kurum sahibi kurar, yöneticisi görür; üye görmez. */
function SsoPage() {
  const { t } = useTranslation()
  const me = useMe()
  useDocumentTitle(t("Kurumsal giriş"))
  const canView = me.role === "owner" || me.role === "admin"
  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title={t("Kurumsal giriş (SSO)")}
        description={t("Çalışanların Entra ID, AD FS, Google Workspace ya da Okta hesabıyla girsin.")}
      />
      {canView ? (
        <SsoWizard isOwner={me.role === "owner"} />
      ) : (
        <EmptyState description={t("Kurumsal giriş ayarlarını kurum yöneticileri görür.")} />
      )}
    </div>
  )
}
