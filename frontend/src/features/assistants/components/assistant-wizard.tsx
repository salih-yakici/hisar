import { useEffect, useMemo, useState } from "react"
import type { FormEvent, ReactNode } from "react"
import { useForm, useWatch } from "react-hook-form"
import { zodResolver } from "@hookform/resolvers/zod"
import { Link, useNavigate } from "@tanstack/react-router"
import { ArrowLeftIcon, ArrowRightIcon, CheckIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { AvatarPicker } from "./avatar-picker"
import { toast } from "sonner"
import { cn } from "cn"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { Stepper } from "@/components/shared/stepper"
import { PageHeader } from "@/components/shared/page-header"
import { UnsavedGuard } from "@/components/shared/unsaved-guard"
import { Button } from "@/components/ui/button"
import { applyServerError } from "@/lib/form-errors"
import { clearSession, draftOver, readSession, useSessionOwner, writeSession } from "@/lib/session-state"
import {
  useCatalog,
  useCreateAssistant,
  useResetAssistantAvatar,
  useUpdateAssistantAvatar,
  useUploadAssistantAvatar,
  useUpdateAssistant,
} from "../hooks/use-assistants"
import { type OnStep, useErrorFocus } from "../hooks/use-error-focus"
import { wizardSchemaFor } from "../schemas"
import type { WizardValues } from "../schemas"
import { WIZARD_STEPS, type WizardStepId } from "../wizard-steps"
import type { Assistant, Template } from "../types"
import { TemplateUpdate } from "@/features/assistants/components/lifecycle/template-update"
import { LifecycleStrip } from "@/features/assistants/components/lifecycle-strip"
import { StepBasics, StepKnowledge } from "./wizard/step-basics"
import { StepBehavior, type GuardSlot } from "./wizard/step-behavior"
import { StepCapabilities } from "./wizard/step-capabilities"
import type { ToolSource } from "./wizard/tools-section"
import { type EvaluationSlot, StepEvaluate } from "./wizard/step-evaluate"
import { StepTry, Summary } from "./wizard/step-try"
import {
  SERVER_ERROR_FIELDS,
  SERVER_FIELDS,
  SERVER_FIELD_MESSAGES,
  fromAssistant,
  definitionOf,
  newAssistantValues,
} from "@/features/assistants/wizard-values"
import { InlineError } from "@/components/shared/inline-error"
import { STORAGE_KEYS } from "@/lib/storage"
import { useTenantLimits } from "@/lib/tenant-limits/hooks"
import { useAvailableModelsQuery } from "@/lib/models/hooks"
import { samplingParamsFor } from "@/lib/models/sampling"
import { reasoningSpecFor } from "@/lib/models/reasoning"
import { useReasoningSync } from "./wizard/reasoning-field"

/**
 * Adım adım asistan formu (docs/10 › Asistanlar, 1.10.4). Oluşturma ve düzenleme aynı akış; adım URL'de.
 * Sağda canlı özet; son adımda kaydetmeden deneme (oluşturmada önizleme ucu, düzenlemede taslak).
 */
type WizardProps = {
  assistant?: Assistant
  initialTemplate?: string
  step: number
  onStep: OnStep
  /** Taslağı düzenleyebilir mi: kişinin kademesi `düzenler` ve üstü (YT3; `access`'ten, rol adından değil) */
  canManage: boolean
  /** Yayınlayabilir mi (Yayınla / Teste yayınla / Üretime al / Bu sürüme dön): `düzenler` kademesi ya da
   * `studio.assistants.publish` izni (YT3 K8; backend `require_level(publish=True)`); verilmezse `canManage` */
  canPublish?: boolean
  /** Başlıktaki işlemler (erişim, şablon dışa aktarma, arşiv / kalıcı silme): kademeye göre rota katmanı verir */
  actions?: ReactNode
  /** Davranış › Koruma içeriği (profil seçimi ve anlamsal anahtar); rota katmanı verir — özellikler birbirini import
   * etmez */
  guard?: (slot: GuardSlot) => ReactNode
  /** "Değerlendir" adımındaki değerlendirme paneli (rota katmanı verir); taslak: kaydedilmemiş ayarlar, notes: başlatma uyarıları (DAK) */
  evaluation?: (slot: EvaluationSlot) => ReactNode
  /** Yeni asistanda başlangıcı (sıfırdan / şablon) değiştir: seçim ekranına döner */
  onChangeStart?: () => void
  /** Yetenekler › Araçlar: yeni araç bağlama ve sistem sağlığı (rota verir, ARC) */
  toolSource?: ToolSource
  /** Kod çalıştırma bu kurulumda açık mı (/auth/me features.code_exec; rota verir — DP) */
  codeExecAvailable?: boolean
  /** Web tarayıcısı bu kurulumda açık mı (/auth/me features.browser; TA) */
  browserAvailable?: boolean
  /** Kurumun tarayıcı izin listesi boş (rota okur; yalnızca yönetici görür) */
  browserNoDomains?: boolean
  /** İnternette arama bu kurulumda açık mı (/auth/me features.web_search; WA) */
  webSearchAvailable?: boolean
  /** Sunum motoru bu kurulumda açık mı (/auth/me features.presentations; SM) */
  presentationsAvailable?: boolean
  /** Kurumun sunum anahtarını değiştirebilir mi (`docgen.templates.manage`; GY 9c): kart notunda Ayarlar bağlantısı */
  canManagePresentations?: boolean
}
/** Dış formsuz adımlar (Değerlendir, Dene ve yayınla): İleri form göndermez, adım değiştirir. */
const UNFRAMED: WizardStepId[] = ["evaluate", "try"]

export function AssistantWizard(props: WizardProps) {
  // Form varsayılanları ilk çizimde sabitlenir: şablon önden doldurulacaksa katalog önce yüklenmeli
  const catalog = useCatalog()
  if (catalog.isPending) return <LoadingSkeleton rows={6} />
  return <WizardBody {...props} templates={catalog.data ?? []} />
}
function WizardBody({
  assistant,
  initialTemplate,
  step,
  onStep,
  canManage,
  canPublish = canManage,
  actions,
  guard,
  evaluation,
  toolSource,
  codeExecAvailable = true,
  browserAvailable = false,
  browserNoDomains = false,
  webSearchAvailable = false,
  presentationsAvailable = false,
  canManagePresentations = false,
  templates,
  onChangeStart,
}: WizardProps & { templates: Template[] }) {
  const editing = !!assistant
  const navigate = useNavigate()
  const { t } = useTranslation()
  const create = useCreateAssistant()
  const update = useUpdateAssistant()
  const setAvatar = useUpdateAssistantAvatar()
  const uploadAvatar = useUploadAssistantAvatar()
  const resetAvatar = useResetAssistantAvatar()
  // Yeni asistanda avatar seçimi bekler; oluşturulunca uygulanır (ADR-039)
  const [pendingAvatar, setPendingAvatar] = useState<{ preset?: string; file?: File } | null>(null)
  const avatarBusy = setAvatar.isPending || uploadAvatar.isPending || resetAvatar.isPending
  const avatarError = setAvatar.error ?? uploadAvatar.error ?? resetAvatar.error
  const [reached, setReached] = useState(editing ? WIZARD_STEPS.length - 1 : step)
  const sessionOwner = useSessionOwner()

  const template = templates.find((x) => x.slug === initialTemplate)
  // Yeni asistan taslağı sekmede kalır: başka sayfaya gidip dönünce form kaldığı yerden (düzenlemede sayfa uyarır)
  const draftKey = assistant ? undefined : `${STORAGE_KEYS.wizardDraft}.${initialTemplate || "blank"}`
  const base: WizardValues = assistant ? fromAssistant(assistant) : newAssistantValues(template)
  // Yarım taslak alan alan korunur: tabandaki alan ve JS tipi tutan her saklı değer (doğrulama göndermede)
  const defaults: WizardValues = draftKey
    ? readSession(draftKey, base, sessionOwner, (raw) => draftOver(base, raw))
    : base
  // Seçim ve talimat sınırları kurumdan (/tenants/me); yüklenince şema yeniden kurulur (DZ5 adım 1)
  const limits = useTenantLimits()
  // Gelişmiş alanların aralığı seçili modelin şemasından (MAY); liste yüklenince şema yeniden kurulur
  const models = useAvailableModelsQuery().data
  const resolver = useMemo(() => zodResolver(wizardSchemaFor(limits, models)), [limits, models])
  const form = useForm<WizardValues>({
    resolver,
    defaultValues: defaults,
    mode: "onSubmit",
    reValidateMode: "onChange",
    shouldFocusError: false, // odak `useErrorFocus`ta
  })
  useReasoningSync(form, !editing) // düşünme seçimi: yeni asistanda modelin önerisi, model değişince temizlik (RE)
  const values = useWatch({ control: form.control, compute: (v) => v })
  const { isDirty } = form.formState
  const pending = create.isPending || update.isPending
  const { fieldsRef, showErrors } = useErrorFocus({ form, step, onStep, pending })
  useEffect(() => {
    if (draftKey && isDirty) writeSession(draftKey, values, sessionOwner)
  }, [draftKey, isDirty, values, sessionOwner])

  async function go(index: number) {
    if (index > step) {
      const fields = WIZARD_STEPS.slice(step, index).flatMap((s) => [...s.fields])
      if (!(await form.trigger(fields))) return showErrors(step)
    }
    setReached((r) => Math.max(r, index))
    onStep(index)
  }

  const submit = form.handleSubmit(async (v) => {
    if (pending) return
    try {
      if (assistant) {
        const saved = await update.mutateAsync({
          id: assistant.id,
          body: {
            name: v.name,
            description: v.description || null,
            definition: definitionOf(v, samplingParamsFor(models, v.model), reasoningSpecFor(models, v.model)),
            collection_ids: v.collection_ids,
          },
        })
        toast.success(t("“{{name}}” taslağı kaydedildi; yayınlayınca kanallara geçer.", { name: saved.name }))
        form.reset(fromAssistant(saved))
      } else {
        const created = await create.mutateAsync({
          template_slug: v.template_slug || null,
          name: v.name,
          description: v.description || null,
          collection_ids: v.collection_ids,
          definition: definitionOf(v, samplingParamsFor(models, v.model), reasoningSpecFor(models, v.model)),
        })
        if (pendingAvatar?.preset) await setAvatar.mutateAsync({ id: created.id, preset: pendingAvatar.preset })
        else if (pendingAvatar?.file) await uploadAvatar.mutateAsync({ id: created.id, file: pendingAvatar.file })
        if (draftKey) clearSession(draftKey, sessionOwner)
        toast.success(t("“{{name}}” taslak olarak oluşturuldu; dene ve yayınla.", { name: created.name }))
        await navigate({
          to: "/assistants/$assistantId",
          params: { assistantId: created.id },
          search: { step: "try" },
        })
      }
    } catch (error) {
      applyServerError(form, error, SERVER_ERROR_FIELDS, SERVER_FIELDS, SERVER_FIELD_MESSAGES)
    }
  })
  async function save() {
    await submit()
    showErrors() // istemci doğrulaması ya da sunucunun alana yazdığı hata
  }

  const last = step === WIZARD_STEPS.length - 1
  const id = WIZARD_STEPS[step].id
  // Formsuz adımlar: dış form yok (panellerin kendi formu iç içe girmesin), sağ özet yok
  const unframed = UNFRAMED.includes(id)
  const Shell = unframed ? "div" : "form"
  return (
    <div className="flex flex-col gap-6">
      {editing && <UnsavedGuard dirty={isDirty && !pending} />}
      <div className="flex flex-col gap-3">
        <Link
          to="/assistants"
          className="inline-flex w-fit items-center gap-1 text-label text-muted-foreground underline-offset-4 hover:underline"
        >
          <ArrowLeftIcon aria-hidden className="size-3.5" /> {t("Asistanlar")}
        </Link>
        <PageHeader
          title={editing ? assistant.name : t("Yeni asistan")}
          description={
            editing ? t("Ayarları adım adım düzenle; kaydetmeden önce dene.") : t("Altı adımda kendi asistanını kur.")
          }
          actions={editing && actions ? <div className="flex flex-wrap items-center gap-2">{actions}</div> : undefined}
        />
        {editing && assistant.archived_at && (
          <p role="status" className="rounded-lg border border-warning/30 bg-warning/5 px-3 py-2 text-sm">
            {t("Bu asistan arşivde: sohbette, API'de, gömülü pencerede ve görevlerde çalışmaz. Konuşmaları okunur.")}
          </p>
        )}
        {editing && canManage && (
          <TemplateUpdate
            assistant={assistant}
            formDirty={isDirty}
            onApplied={(updated) => form.reset(fromAssistant(updated))}
          />
        )}
      </div>
      {/* Yapışık şerit: formla aynı kapsayıcıda durmalı, yoksa form kayınca kaybolur */}
      {editing && (
        <LifecycleStrip
          assistant={assistant}
          canManage={canManage}
          canPublish={canPublish}
          formDirty={isDirty}
          saving={pending}
          saveError={form.formState.errors.root?.message}
          onSave={() => void save()}
        />
      )}

      <Stepper
        steps={WIZARD_STEPS.map((s) => ({ id: s.id, label: t(s.label) }))}
        current={step}
        reached={reached}
        onSelect={(i) => void go(i)}
      />

      {/* Değerlendir ve son adımda dış form yok: panellerin kendi formu iç içe girmesin (geçersiz HTML, Enter yanlış formu
          gönderir). */}
      <Shell
        {...(unframed
          ? {}
          : {
              onSubmit: (e: FormEvent) => {
                e.preventDefault()
                void go(step + 1)
              },
              noValidate: true,
            })}
        className={cn(
          "grid grid-cols-[minmax(0,1fr)] gap-6",
          !unframed && "lg:grid-cols-[minmax(0,1fr)_320px]",
          // Odaklanan ya da hatalı alan (üstte etiketi, altta iletisiyle) yapışık başlığın ve şeridin arkasında kalmaz
          "[&_:is(a,input,textarea,select,button,[data-invalid])]:scroll-mt-(--top) [&_:is(a,input,textarea,select,button,[data-invalid])]:scroll-mb-12",
          editing ? "[--top:--spacing(64)] sm:[--top:--spacing(48)]" : "[--top:--spacing(24)]"
        )}
      >
        <fieldset
          ref={fieldsRef}
          disabled={pending || (!canManage && !unframed)}
          className="flex min-w-0 flex-col gap-6 rounded-xl border bg-card p-5 shadow-xs sm:p-6"
        >
          <legend className="sr-only">{t(WIZARD_STEPS[step].label)}</legend>
          {id === "basics" && (
            <StepBasics
              form={form}
              editing={editing}
              templates={templates}
              onChangeStart={onChangeStart}
              avatar={
                canManage ? (
                  <AvatarPicker
                    value={
                      assistant
                        ? (assistant.avatar ?? null)
                        : pendingAvatar?.preset
                          ? `preset:${pendingAvatar.preset}`
                          : null
                    }
                    seed={assistant?.slug ?? (values.name || "yeni")}
                    name={values.name}
                    assistantId={assistant?.id}
                    pendingFile={assistant ? null : pendingAvatar?.file}
                    busy={avatarBusy}
                    error={avatarError}
                    onPreset={(preset) =>
                      assistant
                        ? setAvatar.mutate(
                            { id: assistant.id, preset },
                            { onSuccess: () => toast.success(t("Avatar güncellendi.")) }
                          )
                        : setPendingAvatar({ preset })
                    }
                    onUpload={(file) =>
                      assistant
                        ? uploadAvatar.mutate(
                            { id: assistant.id, file },
                            { onSuccess: () => toast.success(t("Avatar güncellendi.")) }
                          )
                        : setPendingAvatar({ file })
                    }
                    onReset={() => (assistant ? resetAvatar.mutate(assistant.id) : setPendingAvatar(null))}
                  />
                ) : undefined
              }
            />
          )}
          {id === "knowledge" && <StepKnowledge form={form} />}
          {id === "capabilities" && (
            <StepCapabilities
              form={form}
              self={assistant?.slug}
              toolSource={toolSource}
              codeExecAvailable={codeExecAvailable}
              browserAvailable={browserAvailable}
              browserNoDomains={browserNoDomains}
              webSearchAvailable={webSearchAvailable}
              presentationsAvailable={presentationsAvailable}
              canManagePresentations={canManagePresentations}
            />
          )}
          {id === "behavior" && <StepBehavior form={form} templates={templates} guard={guard} />}
          {id === "evaluate" && (
            <StepEvaluate
              assistant={assistant}
              values={values}
              dirty={isDirty}
              canManage={canManage}
              canPublish={canPublish}
              webSearchAvailable={webSearchAvailable}
              browserAvailable={browserAvailable}
              evaluation={evaluation}
            />
          )}
          {id === "try" && (
            <StepTry assistant={assistant} dirty={isDirty} canManage={canManage} canPublish={canPublish} />
          )}
          {!editing && form.formState.errors.root && <InlineError>{form.formState.errors.root.message}</InlineError>}
          {canManage && (
            <div className="flex flex-wrap items-center gap-3 border-t pt-5">
              {step > 0 && (
                <Button type="button" variant="outline" onClick={() => onStep(step - 1)}>
                  <ArrowLeftIcon aria-hidden /> {t("Geri")}
                </Button>
              )}
              {!last ? (
                <Button type={unframed ? "button" : "submit"} onClick={unframed ? () => void go(step + 1) : undefined}>
                  {t("İleri")} <ArrowRightIcon aria-hidden />
                </Button>
              ) : (
                !editing && (
                  <Button type="button" onClick={() => void save()} disabled={pending}>
                    <CheckIcon aria-hidden />
                    {pending ? t("Kaydediliyor…") : t("Taslak olarak oluştur")}
                  </Button>
                )
              )}
            </div>
          )}
        </fieldset>
        {!unframed && <Summary values={values} templates={templates} assistant={assistant} />}
      </Shell>
    </div>
  )
}
