import { createFileRoute } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"

import { PageHeader } from "@/components/shared/page-header"
import { useMe } from "@/features/auth/hooks/use-me"
import { GuardrailsPanel } from "@/features/guardrails/components/guardrails-panel"
import { SemanticGuardNote } from "@/features/guardrails/components/semantic-guard-note"
import { SandboxDomainsPanel } from "@/features/sandbox/components/sandbox-domains-panel"

export const Route = createFileRoute("/_app/koruma")({
  component: GuardrailsPage,
})

function GuardrailsPage() {
  const { t } = useTranslation()
  const me = useMe()
  const canManage = me.role === "owner" || me.role === "admin"
  return (
    <>
      <PageHeader
        title={t("Koruma kuralları")}
        description={t(
          "Kişisel veriler modele ulaşmadan maskelenir ya da istek engellenir (KVKK). Kurallar tüm asistanlarda ve API'de geçerli."
        )}
      />
      {me.features?.semantic_guard && <SemanticGuardNote />}
      <GuardrailsPanel canManage={canManage} />
      {canManage && (
        <div className="mt-8">
          <SandboxDomainsPanel />
        </div>
      )}
    </>
  )
}
