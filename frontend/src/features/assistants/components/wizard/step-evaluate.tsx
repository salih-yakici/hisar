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
import { type EvaluationBase, type FormChange, FormChanges } from "@/features/assistants/components/form-changes"
import { PublishChecks } from "@/features/assistants/components/lifecycle/publish-dialog"
import { StepHead } from "@/features/assistants/components/wizard/wizard-parts"
import { useAssistants, usePublishCheck } from "@/features/assistants/hooks/use-assistants"
import type { WizardValues } from "@/features/assistants/schemas"
import { type Assistant, type AssistantDraft, hasDefinition } from "@/features/assistants/types"
import { definitionOf } from "@/features/assistants/wizard-values"
import { WEB_SEARCH_TOOL } from "@/lib/web-search/api"

/** Panelin asistandan aldığı her şey: taslak, uyarılar ve formun tabandan farkı. */
export type EvaluationSlot = {
  /** Kaydedilmemiş ayarlar; form değişmemişse null (kayıtlı taslak koşar) */
  draft: AssistantDraft | null
  /** Formun tanımı, değişmemişken de (yan yana koşu) */
  form: AssistantDraft
  /** Başlatma uyarıları */
  notes: ReactNode
  /** Yan yana koşunun uyarıları */
  compareNotes: ReactNode
  /** Asistan tarayıcı kullanıyor (kayıt paneli uyarısı) */
  browser: boolean
  changes: (base: EvaluationBase, children: (changes: FormChange[] | null) => ReactNode) => ReactNode
}

export function StepEvaluate({
  assistant,
  values,
  dirty,
  canManage,
  canPublish = canManage,
  webSearchAvailable = false,
  browserAvailable = false,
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
  /** Bu kurulumda tarayıcı var mı; yoksa asistan sayfa açmaz, uyarı çıkmaz */
  browserAvailable?: boolean
  /** Değerlendirme paneli (rota katmanı verir; özellikler birbirini import etmez) */
  evaluation?: (slot: EvaluationSlot) => ReactNode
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
        <Evaluation
          assistant={assistant}
          values={values}
          dirty={dirty}
          webSearchAvailable={webSearchAvailable}
          browserAvailable={browserAvailable}
          evaluation={evaluation}
        />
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

const codeOnline = (d: { code_exec?: boolean; code_network?: boolean }) => !!d.code_exec && !!d.code_network

/** Uyarılar koşunun gerçek kullanımdan farkıdır (DAK): kod ağsız çalışır, tarayıcı açılmaz, web araması gerçektir. Kod
 * ve web araması doğrudan alt asistanda da aranır; tarayıcı alt asistana verilmez (`run_prepare.py`). Alt asistanın
 * ayarı listedeki taslağından okunur; tanımı görünmüyorsa ya da liste okunamazsa uyarı çıkmaz. */
function Evaluation({
  assistant,
  values,
  dirty,
  webSearchAvailable,
  browserAvailable,
  evaluation,
}: {
  assistant: Assistant
  values: WizardValues
  dirty: boolean
  webSearchAvailable: boolean
  browserAvailable: boolean
  evaluation: (slot: EvaluationSlot) => ReactNode
}) {
  const { t } = useTranslation()
  const models = useAvailableModelsQuery().data
  const assistants = useAssistants(values.delegates.length > 0).data ?? []
  const delegates = assistants.filter((a) => values.delegates.some((d) => d.assistant === a.slug)).filter(hasDefinition)
  const definitions = [values, ...delegates.map((a) => a.definition)]
  const browser = browserAvailable && values.browser
  const form: AssistantDraft = {
    definition: definitionOf(values, samplingParamsFor(models, values.model), reasoningSpecFor(models, values.model)),
    collection_ids: values.collection_ids,
  }
  const web = webSearchAvailable && definitions.some((d) => d.tools?.includes(WEB_SEARCH_TOOL)) && (
    <WarningNote>{t("Web aramaları gerçek yapılır ve aylık haktan düşer.")}</WarningNote>
  )
  return evaluation({
    draft: dirty ? form : null,
    form,
    notes: (
      <>
        {definitions.some(codeOnline) && (
          <WarningNote>
            {t("Değerlendirmede kod internete çıkmaz; internetten veri isteyen sorular geçmeyebilir.")}
          </WarningNote>
        )}
        {web}
      </>
    ),
    compareNotes: (
      <>
        {web}
        {browser && <WarningNote>{t("Tarayıcı sayfa açmaz, kayıtlı yanıt kullanılır.")}</WarningNote>}
      </>
    ),
    browser,
    changes: (base, children) => (
      <FormChanges assistant={assistant} form={form} base={base}>
        {children}
      </FormChanges>
    ),
  })
}
