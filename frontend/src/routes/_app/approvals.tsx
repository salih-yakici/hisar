import { createFileRoute } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"

import { EmptyState } from "@/components/shared/empty-state"
import { PageHeader } from "@/components/shared/page-header"
import { ApprovalsPanel } from "@/features/approvals/components/approvals-panel"
import { useMe } from "@/features/auth/hooks/use-me"
import { useDocumentTitle } from "@/hooks/use-document-title"
import { can } from "@/lib/permissions"

export const Route = createFileRoute("/_app/approvals")({ component: ApprovalsPage })

/** Dört göz (ADR-052): kurumun değişiklik istekleri. */
function ApprovalsPage() {
  const { t } = useTranslation()
  const me = useMe()
  useDocumentTitle(t("Onay istekleri"))
  const canView = can(me, "platform.approvals.review")
  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title={t("Onay istekleri")}
        description={t(
          "Dört göz açıkken yayın, onaylı yazma, skill ve kural değişiklikleri başka bir yöneticinin onayıyla yürürlüğe girer. Onay istekteki hâli uygular; hedef bu arada değiştiyse istek geçersiz olur."
        )}
      />
      {canView ? <ApprovalsPanel /> : <EmptyState description={t("Onay isteklerini kurum yöneticileri görür.")} />}
    </div>
  )
}
