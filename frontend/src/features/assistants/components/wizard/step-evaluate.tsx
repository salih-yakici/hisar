/** Sihirbaz adımı: değerlendir (SAS). Kurumun soru setiyle kalite ölçümü (değerlendirme paneli, rota katmanı verir) ve
 * üstünde kurumun yayın kurallarının durumu (yayın penceresindeki kutunun aynısı, salt okunur). */
import type { ReactNode } from "react"
import { useTranslation } from "react-i18next"
import { WarningNote } from "@/components/shared/warning-note"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { useAvailableModelsQuery } from "@/lib/models/hooks"
import { samplingParamsFor } from "@/lib/models/sampling"
import { reasoningSpecFor } from "@/lib/models/reasoning"
import { PublishChecks } from "@/features/assistants/components/lifecycle/publish-dialog"
import { StepHead } from "@/features/assistants/components/wizard/wizard-parts"
import { useAssistants, usePublishCheck } from "@/features/assistants/hooks/use-assistants"
import type { WizardValues } from "@/features/assistants/schemas"
import { type Assistant, type AssistantDraft, hasDefinition } from "@/features/assistants/types"
import { definitionOf } from "@/features/assistants/wizard-values"
import { WEB_SEARCH_TOOL } from "@/lib/web-search/api"

export function StepEvaluate({
  assistant,
  values,
  dirty,
  canManage,
  canPublish = canManage,
  webSearchAvailable = false,
  evaluation,
}: {
  assistant?: Assistant
  values: WizardValues
  dirty: boolean
  canManage: boolean
  /** Yayın kuralları kutusu yayınlayabilene (yayın penceresiyle aynı kitle) */
  canPublish?: boolean
  /** İnternette arama bu kurulumda açık mı (/auth/me features.web_search); kapalıysa arama yapılmaz, uyarı çıkmaz */
  webSearchAvailable?: boolean
  /** Değerlendirme paneli (rota katmanı verir; özellikler birbirini import etmez); taslak: kaydedilmemiş ayarlar,
   * notes: başlatma uyarıları */
  evaluation?: (draft: AssistantDraft | null, notes: ReactNode) => ReactNode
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
        <Evaluation values={values} dirty={dirty} webSearchAvailable={webSearchAvailable} evaluation={evaluation} />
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
  webSearchAvailable,
  evaluation,
}: {
  values: WizardValues
  dirty: boolean
  webSearchAvailable: boolean
  evaluation: (draft: AssistantDraft | null, notes: ReactNode) => ReactNode
}) {
  const models = useAvailableModelsQuery().data
  const draft: AssistantDraft = {
    definition: definitionOf(values, samplingParamsFor(models, values.model), reasoningSpecFor(models, values.model)),
    collection_ids: values.collection_ids,
  }
  return evaluation(dirty ? draft : null, <EvaluationNotes values={values} webSearchAvailable={webSearchAvailable} />)
}

const codeOnline = (d: { code_exec?: boolean; code_network?: boolean }) => !!d.code_exec && !!d.code_network

/** Koşunun gerçek kullanımdan farkı (DAK): kod ağsız çalışır, web araması gerçektir. Alt asistanın ayarı asistan
 * listesindeki taslağından okunur; tanımı görünmüyorsa ya da liste okunamazsa uyarı çıkmaz (ağ sunucuda kapalıdır). */
function EvaluationNotes({ values, webSearchAvailable }: { values: WizardValues; webSearchAvailable: boolean }) {
  const { t } = useTranslation()
  const own = codeOnline(values)
  const assistants = useAssistants(!own && values.delegates.length > 0)
  const delegated = assistants.data?.some(
    (a) => values.delegates.some((d) => d.assistant === a.slug) && hasDefinition(a) && codeOnline(a.definition)
  )
  return (
    <>
      {(own || delegated) && (
        <WarningNote>
          {t("Değerlendirmede kod internete çıkmaz; internetten veri isteyen sorular geçmeyebilir.")}
        </WarningNote>
      )}
      {webSearchAvailable && values.tools.includes(WEB_SEARCH_TOOL) && (
        <WarningNote>{t("Web aramaları gerçek yapılır ve aylık haktan düşer.")}</WarningNote>
      )}
    </>
  )
}
