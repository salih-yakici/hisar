import { createFileRoute, useNavigate } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"
import { z } from "zod"

import { EmptyState } from "@/components/shared/empty-state"
import { PageHeader } from "@/components/shared/page-header"
import { AssistantStart } from "@/features/assistants/components/assistant-start"
import { TemplateReadinessPanel } from "@/features/assistants/components/template-readiness-parts"
import { GuardProfileField } from "@/features/guardrails/components/guard-profile-field"
import { WIZARD_STEPS } from "@/features/assistants/wizard-steps"
import { useMe } from "@/features/auth/hooks/use-me"
import { useNetworkClosed } from "@/features/sandbox/hooks"
import { useDocumentTitle } from "@/hooks/use-document-title"
import { can } from "@/lib/permissions"
import { ConnectedWizard } from "./-assistant/connected-wizard"

const STEP_IDS = WIZARD_STEPS.map((s) => s.id)
const searchSchema = z.object({
  // Başlangıç tek ekranda: "Sıfırdan başla" (`from=blank`) ya da hazır asistan (`template`); eski `from=template`
  // bağlantısı tek ekrana düşer
  from: z.enum(["blank"]).optional().catch(undefined),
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
  const start = (to: { from?: "blank"; template?: string }) => navigate({ search: to })
  const env = { browser: me.features?.browser ?? false, networkClosed, code: me.features?.code_exec ?? true }
  if (!template && from !== "blank") {
    return (
      <div className="flex flex-col gap-6">
        <PageHeader
          title={t("Yeni asistan")}
          description={t(
            "Hazır bir asistanla başla ya da sıfırdan kur. Hazır asistan başlangıçtır: sonraki adımlarda koleksiyonunu bağlar, talimatı ve araçları değiştirirsin."
          )}
        />
        <AssistantStart
          onBlank={() => start({ from: "blank" })}
          onPick={(slug) => start({ template: slug })}
          env={env}
        />
      </div>
    )
  }
  // Yeni akış her zaman ilk adımdan başlar (URL'deki ileri adım doğrulanmamış alan demektir)
  const stepIndex = Math.max(
    0,
    WIZARD_STEPS.findIndex((s) => s.id === stepId)
  )
  // Sihirbaz her adımda aynı yerde durur: panel gelip gidince yeniden kurulup form hatasını ve avatarı yitirmesin
  return (
    <div className="flex flex-col gap-4">
      {template && stepIndex === 0 && <TemplateReadinessPanel slug={template} env={env} />}
      <ConnectedWizard
        key={template ?? "blank"} // şablon değişince form yeni şablonla kurulur
        guard={(slot) => <GuardProfileField {...slot} />}
        codeExecAvailable={me.features?.code_exec ?? true}
        browserAvailable={me.features?.browser ?? false}
        webSearchAvailable={me.features?.web_search ?? false}
        presentationsAvailable={me.features?.presentations ?? false}
        canManagePresentations={can(me, "docgen.templates.manage")}
        browserNoDomains={networkClosed}
        initialTemplate={template}
        onChangeStart={() => start({})}
        step={stepIndex}
        onStep={(i, o) =>
          navigate({ search: (s) => ({ ...s, step: WIZARD_STEPS[i].id }), replace: false, resetScroll: !o?.keepScroll })
        }
        canManage
      />
    </div>
  )
}
