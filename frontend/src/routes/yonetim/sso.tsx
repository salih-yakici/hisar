import { createFileRoute } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"

import { PageHeader } from "@/components/shared/page-header"
import { SsoPanel } from "@/features/ops/components/sso-panel"

export const Route = createFileRoute("/yonetim/sso")({ component: SsoPage })

function SsoPage() {
  const { t } = useTranslation()
  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title={t("SSO onayları")}
        description={t(
          "Kurumların kendi kimlik sağlayıcısıyla giriş istekleri. Meta veri adresinin kuruma ait olduğunu ve alan adının doğrulandığını kontrol et."
        )}
      />
      <SsoPanel />
    </div>
  )
}
