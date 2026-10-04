import { createFileRoute } from "@tanstack/react-router"

import { PageHeader } from "@/components/shared/page-header"
import { useMe } from "@/features/auth/hooks/use-me"
import { GuardrailsPanel } from "@/features/guardrails/components/guardrails-panel"

export const Route = createFileRoute("/_app/koruma")({
  component: GuardrailsPage,
})

function GuardrailsPage() {
  const me = useMe()
  const canManage = me.role === "owner" || me.role === "admin"
  return (
    <>
      <PageHeader
        title="Koruma kuralları"
        description="Kişisel veriler modele ulaşmadan maskelenir ya da istek engellenir (KVKK). Kurallar tüm asistanlarda ve API'de geçerli."
      />
      <GuardrailsPanel canManage={canManage} />
    </>
  )
}
