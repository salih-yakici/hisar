import { Link, Navigate, createFileRoute, useNavigate } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"
import { z } from "zod"

import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { Button } from "@/components/ui/button"
import { AccessButton, canChangeAccess } from "@/features/assistants/components/access-panel"
import { ArchiveControls } from "@/features/assistants/components/archive-controls"
import { AssistantWizard } from "@/features/assistants/components/assistant-wizard"
import { ExportTemplateButton } from "@/features/assistants/components/lifecycle/export-template"
import { DependencyStrip } from "@/features/assistants/components/dependency-issues"
import { SetupStrip } from "@/features/assistants/components/template-readiness"
import { EvalPanel } from "@/features/evaluations/components/eval-panel"
import { GuardrailSummary } from "@/features/guardrails/components/guardrail-summary"
import { useAssistant } from "@/features/assistants/hooks/use-assistants"
import { hasDefinition } from "@/features/assistants/types"
import { WIZARD_STEPS } from "@/features/assistants/schemas"
import { useMe } from "@/features/auth/hooks/use-me"
import { AssistantMemory } from "@/features/memory/components/assistant-memory"
import { useNetworkClosed } from "@/features/sandbox/hooks"
import { useTenant } from "@/features/tenant/hooks/use-tenant"
import { useDocumentTitle } from "@/hooks/use-document-title"
import { ApiError } from "@/lib/api-error"
import { can } from "@/lib/permissions"

const STEP_IDS = WIZARD_STEPS.map((s) => s.id) as [string, ...string[]]
const searchSchema = z.object({
  step: z.enum(STEP_IDS).optional().catch(undefined),
  /** Değerlendirme panelinde açılacak sekme (istatistikten "Adaylara bak", ADR-036) */
  tab: z.enum(["candidates"]).optional().catch(undefined),
})

export const Route = createFileRoute("/_app/assistants/$assistantId")({
  validateSearch: searchSchema,
  component: AssistantPage,
})

function AssistantPage() {
  const { t } = useTranslation()
  const { assistantId } = Route.useParams()
  const { step, tab } = Route.useSearch()
  const navigate = useNavigate({ from: Route.fullPath })
  const me = useMe()
  const tenant = useTenant()
  const assistant = useAssistant(assistantId)
  useDocumentTitle(assistant.data?.name ?? t("Asistan"))
  // Modül yöneticisi: kurum geneli ayarlar (tarayıcı izin listesi, koruma kuralları, bellek); asistanın düğmeleri
  // ise kişinin bu asistandaki kademesinden (`access`, YT3) — rol adına bakılmaz
  const canManage = can(me, "studio.assistants.manage")
  // Tarayıcı izin listesi (TA): yalnızca yönetici okur; boşsa sihirbaz uyarır
  const networkClosed = useNetworkClosed(canManage && (me.features?.browser ?? false))
  if (assistant.isPending) return <LoadingSkeleton rows={5} />
  if (assistant.isError) {
    if (assistant.error instanceof ApiError && assistant.error.status === 404) {
      return (
        <EmptyState
          description={t("Bu asistan bulunamadı: silinmiş ya da erişimin yok.")}
          action={
            <Button asChild variant="outline">
              <Link to="/assistants">{t("Asistanlara dön")}</Link>
            </Button>
          }
        />
      )
    }
    return <ErrorState error={assistant.error} onRetry={() => assistant.refetch()} />
  }
  if (!hasDefinition(assistant.data)) {
    // YT3 K7: yalnızca kullanana vitrin; Studio düzenleyicisi açılmaz, asistan doğrudan sohbet ekranında açılır
    return <Navigate to="/chat" search={{ assistant: assistant.data.id }} replace />
  }
  const current = assistant.data
  const canEdit = current.access === "edit" || current.access === "delete"
  // Yayın `düzenler` kademesi ya da yayın izniyle (YT3 K8): yayıncı taslağı düzenlemeden yayınlar ve sürüme döner
  const canPublish = canEdit || can(me, "studio.assistants.publish")
  // Kalıcı silme: `siler` kademesi ya da silme izni (karar 10: izin düzenleme vermez, yalnızca arşivdekini siler)
  const canDelete = current.access === "delete" || can(me, "studio.assistants.delete")
  // Görür kademesi yalnızca dener ve okur: doğrudan son adım
  const fallback = canEdit ? 0 : WIZARD_STEPS.length - 1
  const index = WIZARD_STEPS.findIndex((s) => s.id === step)
  return (
    <>
      <DependencyStrip assistantId={current.id} onStep={(id) => navigate({ search: { step: id } })} />
      {canManage && (
        <SetupStrip
          assistant={assistant.data}
          env={{
            browser: me.features?.browser ?? false,
            networkClosed,
            code: me.features?.code_exec ?? true,
          }}
        />
      )}
      <AssistantWizard
        guard={<GuardrailSummary canManage={canManage} />}
        actions={
          <>
            {canChangeAccess(current) && <AccessButton assistant={current} />}
            {can(me, "studio.assistants.publish") && !current.archived_at && (
              <ExportTemplateButton id={current.id} slug={current.slug} />
            )}
            {(canEdit || (canDelete && current.archived_at)) && (
              <ArchiveControls
                assistant={current}
                canArchive={canEdit}
                canDelete={canDelete}
                onDeleted={() => navigate({ to: "/assistants" })}
              />
            )}
          </>
        }
        codeExecAvailable={me.features?.code_exec ?? true}
        browserAvailable={me.features?.browser ?? false}
        browserNoDomains={networkClosed}
        promptMax={tenant.data?.limits.assistant_prompt_max_chars}
        evaluation={(draft) => (
          <EvalPanel
            assistantId={current.id}
            draft={draft}
            initialTab={tab}
            environments={{
              test: current.test_version ?? null,
              production: current.published_version ?? null,
            }}
          />
        )}
        openEvaluation={tab !== undefined}
        key={assistant.data.id}
        assistant={assistant.data}
        step={index >= 0 ? index : fallback}
        onStep={(i) => navigate({ search: { step: WIZARD_STEPS[i].id } })}
        canManage={canEdit}
        canPublish={canPublish}
      />
      {canManage && assistant.data.definition.assistant_memory && <AssistantMemory assistantId={assistant.data.id} />}
    </>
  )
}
