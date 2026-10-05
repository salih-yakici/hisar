import { createFileRoute, useNavigate } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"
import { z } from "zod"

import { EmptyState } from "@/components/shared/empty-state"
import { AssistantWizard } from "@/features/assistants/components/assistant-wizard"
import { GuardrailSummary } from "@/features/guardrails/components/guardrail-summary"
import { WIZARD_STEPS } from "@/features/assistants/schemas"
import { useMe } from "@/features/auth/hooks/use-me"
import { useDocumentTitle } from "@/hooks/use-document-title"

const STEP_IDS = WIZARD_STEPS.map((s) => s.id) as [string, ...string[]]
const searchSchema = z.object({
  sablon: z.string().max(60).optional().catch(undefined),
  adim: z.enum(STEP_IDS).optional().catch(undefined),
})

export const Route = createFileRoute("/_app/asistanlar/yeni")({
  validateSearch: searchSchema,
  component: NewAssistantPage,
})

function NewAssistantPage() {
  const { t } = useTranslation()
  useDocumentTitle(t("Yeni asistan"))
  const me = useMe()
  const canManage = me.role === "owner" || me.role === "admin"
  const { sablon, adim } = Route.useSearch()
  const navigate = useNavigate({ from: Route.fullPath })
  if (!canManage) return <EmptyState description={t("Asistanı kurum yöneticisi oluşturur.")} />
  // Yeni akış her zaman ilk adımdan başlar (URL'deki ileri adım doğrulanmamış alan demektir)
  const step = Math.max(
    0,
    WIZARD_STEPS.findIndex((s) => s.id === adim)
  )
  return (
    <AssistantWizard
      guard={<GuardrailSummary />}
      initialTemplate={sablon}
      step={step}
      onStep={(i) => navigate({ search: (s) => ({ ...s, adim: WIZARD_STEPS[i].id }), replace: false })}
      canManage
    />
  )
}
