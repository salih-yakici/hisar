/** Sihirbaz adımı: değerlendir (SAS). Kurumun soru setiyle kalite ölçümü (değerlendirme paneli, rota katmanı verir) ve
 * üstünde kurumun yayın kurallarının durumu (yayın penceresindeki kutunun aynısı, salt okunur). */
import type { ReactNode } from "react"
import { useTranslation } from "react-i18next"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { useAvailableModelsQuery } from "@/lib/models/hooks"
import { samplingParamsFor } from "@/lib/models/sampling"
import { reasoningSpecFor } from "@/lib/models/reasoning"
import { PublishChecks } from "@/features/assistants/components/lifecycle/publish-dialog"
import { StepHead } from "@/features/assistants/components/wizard/wizard-parts"
import { usePublishCheck } from "@/features/assistants/hooks/use-assistants"
import type { WizardValues } from "@/features/assistants/schemas"
import type { Assistant, AssistantDraft } from "@/features/assistants/types"
import { definitionOf } from "@/features/assistants/wizard-values"

export function StepEvaluate({
  assistant,
  values,
  dirty,
  canManage,
  canPublish = canManage,
  evaluation,
}: {
  assistant?: Assistant
  values: WizardValues
  dirty: boolean
  canManage: boolean
  /** Yayın kuralları kutusu yayınlayabilene (yayın penceresiyle aynı kitle) */
  canPublish?: boolean
  /** Değerlendirme paneli (rota katmanı verir; özellikler birbirini import etmez); taslak: kaydedilmemiş ayarlar */
  evaluation?: (draft: AssistantDraft | null) => ReactNode
}) {
  const { t } = useTranslation()
  if (!assistant) {
    return (
      <>
        <StepHead
          title={t("Değerlendir")}
          body={t("Asistanı taslak olarak oluştur; sonra burada kalitesini ölçersin.")}
        />
        <p className="rounded-lg border border-dashed bg-card p-5 text-sm text-muted-foreground">
          {t("Oluşturduktan sonra bu adımda kurumunun soru setiyle kaliteyi ölçer, yayın kurallarını görürsün.")}
        </p>
      </>
    )
  }
  return (
    <>
      <StepHead
        title={t("Değerlendir")}
        body={
          dirty
            ? t("Kaydedilmemiş değişiklik var: değerlendirme formdaki ayarlarla koşar.")
            : t("Taslağı kurumunun soru setiyle ölç.")
        }
      />
      {canPublish && <RulesBox assistantId={assistant.id} />}
      {canManage && evaluation ? (
        <Evaluation values={values} dirty={dirty} evaluation={evaluation} />
      ) : (
        !canPublish && (
          <p className="text-sm text-muted-foreground">{t("Değerlendirmeyi asistanı düzenleyebilenler çalıştırır.")}</p>
        )
      )}
    </>
  )
}

function RulesBox({ assistantId }: { assistantId: string }) {
  const check = usePublishCheck(assistantId)
  if (check.isPending) return <LoadingSkeleton rows={2} />
  if (check.isError) return <ErrorState error={check.error} onRetry={() => void check.refetch()} />
  return <PublishChecks check={check.data} />
}

function Evaluation({
  values,
  dirty,
  evaluation,
}: {
  values: WizardValues
  dirty: boolean
  evaluation: (draft: AssistantDraft | null) => ReactNode
}) {
  const models = useAvailableModelsQuery().data
  const draft: AssistantDraft = {
    definition: definitionOf(values, samplingParamsFor(models, values.model), reasoningSpecFor(models, values.model)),
    collection_ids: values.collection_ids,
  }
  return evaluation(dirty ? draft : null)
}
