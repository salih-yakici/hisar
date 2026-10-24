import { createFileRoute, useNavigate } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"
import { z } from "zod"

import { EmptyState } from "@/components/shared/empty-state"
import { PageHeader } from "@/components/shared/page-header"
import { AssistantWizard } from "@/features/assistants/components/assistant-wizard"
import { StartChooser, TemplatePicker } from "@/features/assistants/components/template-picker"
import { GuardrailSummary } from "@/features/guardrails/components/guardrail-summary"
import { WIZARD_STEPS } from "@/features/assistants/schemas"
import { useMe } from "@/features/auth/hooks/use-me"
import { useSandboxDomains } from "@/features/sandbox/hooks"
import { useTenant } from "@/features/tenant/hooks/use-tenant"
import { useDocumentTitle } from "@/hooks/use-document-title"

const STEP_IDS = WIZARD_STEPS.map((s) => s.id) as [string, ...string[]]
const searchSchema = z.object({
  // Başlangıç: önce sıfırdan / şablondan seçimi; şablon seçilince sihirbaz o şablonla açılır
  baslangic: z.enum(["bos", "sablon"]).optional().catch(undefined),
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
  const tenant = useTenant()
  const canManage = me.role === "owner" || me.role === "admin"
  // Tarayıcı izin listesi (TA): yalnızca yönetici okur; boşsa sihirbaz uyarır
  const domains = useSandboxDomains(canManage && (me.features?.browser ?? false))
  const { baslangic, sablon, adim } = Route.useSearch()
  const navigate = useNavigate({ from: Route.fullPath })
  if (!canManage) return <EmptyState description={t("Asistanı kurum yöneticisi oluşturur.")} />
  const start = (to: { baslangic?: "bos" | "sablon"; sablon?: string }) => navigate({ search: to })
  if (!sablon && baslangic !== "bos") {
    return (
      <div className="flex flex-col gap-6">
        <PageHeader
          title={t("Yeni asistan")}
          description={t("Asistanını sıfırdan kur ya da hazır bir şablonla başla.")}
        />
        {baslangic === "sablon" ? (
          <TemplatePicker
            onPick={(slug) => start({ sablon: slug })}
            onBack={() => start({})}
            onBlank={() => start({ baslangic: "bos" })}
          />
        ) : (
          <StartChooser
            onBlank={() => start({ baslangic: "bos" })}
            onTemplates={() => start({ baslangic: "sablon" })}
          />
        )}
      </div>
    )
  }
  // Yeni akış her zaman ilk adımdan başlar (URL'deki ileri adım doğrulanmamış alan demektir)
  const step = Math.max(
    0,
    WIZARD_STEPS.findIndex((s) => s.id === adim)
  )
  return (
    <AssistantWizard
      guard={<GuardrailSummary canManage={canManage} />}
      codeExecAvailable={me.features?.code_exec ?? true}
      browserAvailable={me.features?.browser ?? false}
      browserNoDomains={domains.isSuccess && domains.data.length === 0}
      promptMax={tenant.data?.limits.assistant_prompt_max_chars}
      initialTemplate={sablon}
      onChangeStart={() => start({ baslangic: sablon ? "sablon" : undefined })}
      step={step}
      onStep={(i) => navigate({ search: (s) => ({ ...s, adim: WIZARD_STEPS[i].id }), replace: false })}
      canManage
    />
  )
}
