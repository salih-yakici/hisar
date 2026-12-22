import { createFileRoute, useNavigate } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"
import { z } from "zod"

import { EmptyState } from "@/components/shared/empty-state"
import { PageHeader } from "@/components/shared/page-header"
import { AssistantWizard } from "@/features/assistants/components/assistant-wizard"
import { StartChooser } from "@/features/assistants/components/start-chooser"
import { TemplatePicker } from "@/features/assistants/components/template-picker"
import { TemplateReadinessPanel } from "@/features/assistants/components/template-readiness-parts"
import { GuardProfileField } from "@/features/guardrails/components/guard-profile-field"
import { WIZARD_STEPS } from "@/features/assistants/wizard-steps"
import { useMe } from "@/features/auth/hooks/use-me"
import { useNetworkClosed } from "@/features/sandbox/hooks"
import { useDocumentTitle } from "@/hooks/use-document-title"
import { can } from "@/lib/permissions"

const STEP_IDS = WIZARD_STEPS.map((s) => s.id)
const searchSchema = z.object({
  // Başlangıç: önce sıfırdan / şablondan seçimi; şablon seçilince sihirbaz o şablonla açılır
  from: z.enum(["blank", "template"]).optional().catch(undefined),
  template: z.string().max(60).optional().catch(undefined),
  step: z.enum(STEP_IDS).optional().catch(undefined),
})

export const Route = createFileRoute("/_app/assistants/new")({
  validateSearch: searchSchema,
  component: NewAssistantPage,
})

function NewAssistantPage() {
  const { t } = useTranslation()
  useDocumentTitle(t("Yeni asistan"))
  const me = useMe()
  const canManage = can(me, "studio.assistants.manage")
  // Tarayıcı izin listesi (TA): yalnızca yönetici okur; boşsa sihirbaz uyarır
  const networkClosed = useNetworkClosed(canManage && (me.features?.browser ?? false))
  const { from, template, step: stepId } = Route.useSearch()
  const navigate = useNavigate({ from: Route.fullPath })
  if (!canManage) return <EmptyState description={t("Asistanı kurum yöneticisi oluşturur.")} />
  const start = (to: { from?: "blank" | "template"; template?: string }) => navigate({ search: to })
  if (!template && from !== "blank") {
    return (
      <div className="flex flex-col gap-6">
        <PageHeader
          title={t("Yeni asistan")}
          description={t("Asistanını sıfırdan kur ya da hazır bir şablonla başla.")}
        />
        {from === "template" ? (
          <TemplatePicker
            onPick={(slug) => start({ template: slug })}
            onBack={() => start({})}
            onBlank={() => start({ from: "blank" })}
          />
        ) : (
          <StartChooser onBlank={() => start({ from: "blank" })} onTemplates={() => start({ from: "template" })} />
        )}
      </div>
    )
  }
  // Yeni akış her zaman ilk adımdan başlar (URL'deki ileri adım doğrulanmamış alan demektir)
  const stepIndex = Math.max(
    0,
    WIZARD_STEPS.findIndex((s) => s.id === stepId)
  )
  const wizard = (
    <AssistantWizard
      guard={(slot) => <GuardProfileField {...slot} />}
      codeExecAvailable={me.features?.code_exec ?? true}
      browserAvailable={me.features?.browser ?? false}
      webSearchAvailable={me.features?.web_search ?? false}
      presentationsAvailable={me.features?.presentations ?? false}
      canManagePresentations={can(me, "docgen.templates.manage")}
      browserNoDomains={networkClosed}
      initialTemplate={template}
      onChangeStart={() => start({ from: template ? "template" : undefined })}
      step={stepIndex}
      onStep={(i) => navigate({ search: (s) => ({ ...s, step: WIZARD_STEPS[i].id }), replace: false })}
      canManage
    />
  )
  if (!template || stepIndex > 0) return wizard
  const env = { browser: me.features?.browser ?? false, networkClosed, code: me.features?.code_exec ?? true }
  return (
    <div className="flex flex-col gap-4">
      <TemplateReadinessPanel slug={template} env={env} />
      {wizard}
    </div>
  )
}
