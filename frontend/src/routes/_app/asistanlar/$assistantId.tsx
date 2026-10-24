import { Link, createFileRoute, useNavigate } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"
import { z } from "zod"

import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { Button } from "@/components/ui/button"
import { AssistantWizard } from "@/features/assistants/components/assistant-wizard"
import { DependencyStrip } from "@/features/assistants/components/dependency-issues"
import { EvalPanel } from "@/features/evaluations/components/eval-panel"
import { GuardrailSummary } from "@/features/guardrails/components/guardrail-summary"
import { useAssistant } from "@/features/assistants/hooks/use-assistants"
import { WIZARD_STEPS } from "@/features/assistants/schemas"
import { useMe } from "@/features/auth/hooks/use-me"
import { useSandboxDomains } from "@/features/sandbox/hooks"
import { useTenant } from "@/features/tenant/hooks/use-tenant"
import { useDocumentTitle } from "@/hooks/use-document-title"
import { ApiError } from "@/lib/api-error"

const STEP_IDS = WIZARD_STEPS.map((s) => s.id) as [string, ...string[]]
const searchSchema = z.object({
  adim: z.enum(STEP_IDS).optional().catch(undefined),
  /** Değerlendirme panelinde açılacak sekme (istatistikten "Adaylara bak", ADR-036) */
  sekme: z.enum(["adaylar"]).optional().catch(undefined),
})

export const Route = createFileRoute("/_app/asistanlar/$assistantId")({
  validateSearch: searchSchema,
  component: AssistantPage,
})

function AssistantPage() {
  const { t } = useTranslation()
  const { assistantId } = Route.useParams()
  const { adim, sekme } = Route.useSearch()
  const navigate = useNavigate({ from: Route.fullPath })
  const me = useMe()
  const tenant = useTenant()
  const assistant = useAssistant(assistantId)
  useDocumentTitle(assistant.data?.name ?? t("Asistan"))
  const canManage = me.role === "owner" || me.role === "admin"
  // Tarayıcı izin listesi (TA): yalnızca yönetici okur; boşsa sihirbaz uyarır
  const domains = useSandboxDomains(canManage && (me.features?.browser ?? false))
  if (assistant.isPending) return <LoadingSkeleton rows={5} />
  if (assistant.isError) {
    if (assistant.error instanceof ApiError && assistant.error.status === 404) {
      return (
        <EmptyState
          description={t("Bu asistan bulunamadı: silinmiş ya da erişimin yok.")}
          action={
            <Button asChild variant="outline">
              <Link to="/asistanlar">{t("Asistanlara dön")}</Link>
            </Button>
          }
        />
      )
    }
    return <ErrorState error={assistant.error} onRetry={() => assistant.refetch()} />
  }
  // Üye yalnızca dener: doğrudan son adım
  const fallback = canManage ? 0 : WIZARD_STEPS.length - 1
  const index = WIZARD_STEPS.findIndex((s) => s.id === adim)
  return (
    <>
      {canManage && (
        <DependencyStrip assistantId={assistant.data.id} onStep={(id) => navigate({ search: { adim: id } })} />
      )}
      <AssistantWizard
        guard={<GuardrailSummary canManage={canManage} />}
        isOwner={me.role === "owner"}
        codeExecAvailable={me.features?.code_exec ?? true}
        browserAvailable={me.features?.browser ?? false}
        browserNoDomains={domains.isSuccess && domains.data.length === 0}
        promptMax={tenant.data?.limits.assistant_prompt_max_chars}
        evaluation={(draft) => (
          <EvalPanel
            assistantId={assistant.data.id}
            draft={draft}
            initialTab={sekme}
            environments={{
              test: assistant.data.test_version ?? null,
              production: assistant.data.published_version ?? null,
            }}
          />
        )}
        openEvaluation={sekme !== undefined}
        key={assistant.data.id}
        assistant={assistant.data}
        step={index >= 0 ? index : fallback}
        onStep={(i) => navigate({ search: { adim: WIZARD_STEPS[i].id } })}
        canManage={canManage}
      />
    </>
  )
}
