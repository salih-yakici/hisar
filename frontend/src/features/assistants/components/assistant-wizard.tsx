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
import { WIZARD_STEPS, wizardSchemaFor } from "../schemas"
import type { WizardValues } from "../schemas"
import type { Assistant, AssistantDraft, Template } from "../types"
import { TemplateUpdate } from "@/features/assistants/components/lifecycle/template-update"
import { LifecycleStrip } from "@/features/assistants/components/lifecycle-strip"
import { StepBasics, StepKnowledge } from "./wizard/step-basics"
import { StepBehavior, StepGuard } from "./wizard/step-behavior"
import { StepCapabilities } from "./wizard/step-capabilities"
import { StepTry, Summary } from "./wizard/step-try"
import {
  SERVER_FIELDS,
  BLANK,
  OUTCOME_OFF,
  VOICE_OFF,
  fromTemplate,
  fromAssistant,
  definitionOf,
} from "@/features/assistants/wizard-values"
import { NEW_ASSISTANT_RETRIEVAL_MODE } from "@/features/assistants/retrieval"
import { InlineError } from "@/components/shared/inline-error"
import { STORAGE_KEYS } from "@/lib/storage"
import { useTenantLimits } from "@/lib/tenant-limits/hooks"
import { useAvailableModelsQuery } from "@/lib/models/hooks"
import { samplingParamsFor } from "@/lib/models/sampling"

/**
 * Adım adım asistan formu (docs/10 › Asistanlar, 1.10.4). Oluşturma ve düzenleme aynı akış; adım URL'de.
 * Sağda canlı özet; son adımda kaydetmeden deneme (oluşturmada önizleme ucu, düzenlemede taslak).
 */
type WizardProps = {
  assistant?: Assistant
  initialTemplate?: string
  step: number
  onStep: (index: number) => void
  /** Taslağı düzenleyebilir mi: kişinin kademesi `düzenler` ve üstü (YT3; `access`'ten, rol adından değil) */
  canManage: boolean
  /** Yayınlayabilir mi (Yayınla / Teste yayınla / Üretime al / Bu sürüme dön): `düzenler` kademesi ya da
   * `studio.assistants.publish` izni (YT3 K8; backend `require_level(publish=True)`); verilmezse `canManage` */
  canPublish?: boolean
  /** Başlıktaki işlemler (erişim, şablon dışa aktarma, arşiv / kalıcı silme): kademeye göre rota katmanı verir */
  actions?: ReactNode
  /** "Koruma" adımının içeriği (koruma kuralları özeti); rota katmanı verir — özellikler birbirini import etmez */
  guard?: ReactNode
  /** "Dene ve yayınla" adımındaki değerlendirme sekmesi (rota katmanı verir); taslak: kaydedilmemiş ayarlar */
  evaluation?: (draft: AssistantDraft | null) => ReactNode
  /** Yeni asistanda başlangıcı (sıfırdan / şablon) değiştir: seçim ekranına döner */
  onChangeStart?: () => void
  /** Son adım değerlendirme sekmesiyle açılsın (istatistikten "Adaylara bak") */
  openEvaluation?: boolean
  /** Kod çalıştırma bu kurulumda açık mı (/auth/me features.code_exec; rota verir — DP) */
  codeExecAvailable?: boolean
  /** Web tarayıcısı bu kurulumda açık mı (/auth/me features.browser; TA) */
  browserAvailable?: boolean
  /** Kurumun tarayıcı izin listesi boş (rota okur; yalnızca yönetici görür) */
  browserNoDomains?: boolean
}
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
  openEvaluation,
  codeExecAvailable = true,
  browserAvailable = false,
  browserNoDomains = false,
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
  const base: WizardValues = assistant
    ? fromAssistant(assistant)
    : {
        template_slug: "",
        name: template?.name ?? "",
        description: "",
        collection_ids: [],
        tools: [],
        skills: [],
        mcp: [],
        mcp_write: false,
        code_exec: false,
        code_network: false,
        planning: false,
        subtasks: false,
        user_memory: false,
        assistant_memory: false,
        plan_approval: false,
        task_memory: false,
        browser: false,
        browser_read_only: false,
        retrieval_mode: NEW_ASSISTANT_RETRIEVAL_MODE,
        voice: VOICE_OFF,
        outcome: OUTCOME_OFF,
        api_write: "off",
        api_auto_tools: [],
        delegates: [],
        stream: true,
        model: "strong",
        temperature: 0.2,
        max_tool_calls: 8,
        context_keep_pct: null,
        output_format: "markdown",
        sampling: {}, // yeni asistanda gelişmiş ayar yok: model kendi önerisiyle (MAY)
        system_prompt: "",
        ...(template ? fromTemplate(template) : BLANK),
      }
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
  })
  const values = useWatch({ control: form.control, compute: (v) => v })
  const { isDirty } = form.formState
  const pending = create.isPending || update.isPending
  useEffect(() => {
    if (draftKey && isDirty) writeSession(draftKey, values, sessionOwner)
  }, [draftKey, isDirty, values, sessionOwner])

  async function go(index: number) {
    if (index > step) {
      const fields = WIZARD_STEPS.slice(step, index).flatMap((s) => [...s.fields])
      if (!(await form.trigger(fields))) return
    }
    setReached((r) => Math.max(r, index))
    onStep(index)
  }

  const save = form.handleSubmit(
    async (v) => {
      if (pending) return
      try {
        if (assistant) {
          const saved = await update.mutateAsync({
            id: assistant.id,
            body: {
              name: v.name,
              description: v.description || null,
              definition: definitionOf(v, samplingParamsFor(models, v.model)),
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
            definition: definitionOf(v, samplingParamsFor(models, v.model)),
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
        applyServerError(form, error, { tool_limit_reached: "tools", assistant_limit_reached: "name" }, SERVER_FIELDS)
        const first = WIZARD_STEPS.findIndex((s) => s.fields.some((f) => form.getFieldState(f).invalid))
        if (first >= 0) onStep(first)
      }
    },
    (errors) => {
      const first = WIZARD_STEPS.findIndex((s) => s.fields.some((f) => f in errors))
      if (first >= 0) onStep(first)
    }
  )

  const last = step === WIZARD_STEPS.length - 1
  const Shell = last ? "div" : "form"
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
        {editing && <LifecycleStrip assistant={assistant} canPublish={canPublish} formDirty={isDirty} />}
      </div>

      <Stepper
        steps={WIZARD_STEPS.map((s) => ({ id: s.id, label: t(s.label) }))}
        current={step}
        reached={reached}
        onSelect={(i) => void go(i)}
      />

      {/* Son adımda dış form yok: sohbetin kendi formu iç içe girmesin (geçersiz HTML, Enter yanlış formu gönderir). */}
      <Shell
        {...(last
          ? {}
          : {
              onSubmit: (e: FormEvent) => {
                e.preventDefault()
                void go(step + 1)
              },
              noValidate: true,
            })}
        className={cn("grid grid-cols-[minmax(0,1fr)] gap-6", !last && "lg:grid-cols-[minmax(0,1fr)_320px]")}
      >
        <fieldset
          disabled={pending || (!canManage && !last)}
          className="flex min-w-0 flex-col gap-6 rounded-xl border bg-card p-5 shadow-xs sm:p-6"
        >
          <legend className="sr-only">{t(WIZARD_STEPS[step].label)}</legend>
          {step === 0 && (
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
          {step === 1 && <StepKnowledge form={form} />}
          {step === 2 && (
            <StepCapabilities
              form={form}
              self={assistant?.slug}
              codeExecAvailable={codeExecAvailable}
              browserAvailable={browserAvailable}
              browserNoDomains={browserNoDomains}
            />
          )}
          {step === 3 && <StepBehavior form={form} templates={templates} />}
          {step === 4 && <StepGuard guard={guard} />}
          {step === 5 && (
            <StepTry
              assistant={assistant}
              values={values}
              dirty={isDirty}
              canManage={canManage}
              canPublish={canPublish}
              evaluation={evaluation}
              openEvaluation={openEvaluation}
            />
          )}
          {form.formState.errors.root && <InlineError>{form.formState.errors.root.message}</InlineError>}
          {canManage && (
            <div className="flex flex-wrap items-center gap-3 border-t pt-5">
              {step > 0 && (
                <Button type="button" variant="outline" onClick={() => onStep(step - 1)}>
                  <ArrowLeftIcon aria-hidden /> {t("Geri")}
                </Button>
              )}
              {!last ? (
                <Button type="submit">
                  {t("İleri")} <ArrowRightIcon aria-hidden />
                </Button>
              ) : (
                <Button type="button" onClick={() => void save()} disabled={pending || (editing && !isDirty)}>
                  <CheckIcon aria-hidden />
                  {pending ? t("Kaydediliyor…") : editing ? t("Taslağı kaydet") : t("Taslak olarak oluştur")}
                </Button>
              )}
              {editing && !last && isDirty && (
                <Button type="button" variant="ghost" onClick={() => void save()}>
                  {t("Taslağı şimdi kaydet")}
                </Button>
              )}
              <span className="text-label text-muted-foreground" aria-live="polite">
                {editing ? (isDirty ? t("Kaydedilmemiş değişiklik var.") : t("Taslak kayıtlı.")) : ""}
              </span>
            </div>
          )}
        </fieldset>
        {!last && <Summary values={values} templates={templates} assistant={assistant} />}
      </Shell>
    </div>
  )
}
