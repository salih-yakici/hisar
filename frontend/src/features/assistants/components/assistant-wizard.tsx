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
import { UnsavedGuard } from "@/components/shared/unsaved-guard"
import { Button } from "@/components/ui/button"
import { applyServerError } from "@/lib/form-errors"
import { parseGroups } from "@/lib/groups"
import { clearSession, readSession, writeSession } from "@/lib/session-state"
import {
  useCatalog,
  useCreateAssistant,
  useResetAssistantAvatar,
  useSetAssistantAccess,
  useSetAssistantAvatar,
  useUploadAssistantAvatar,
  useUpdateAssistant,
} from "../hooks/use-assistants"
import { PROMPT_MAX_DEFAULT, VOICE_OFF, WIZARD_STEPS, wizardSchemaFor } from "../schemas"
import type { WizardValues } from "../schemas"
import type { Assistant, AssistantDraft, Template } from "../types"
import { ArchiveControls } from "./archive-controls"
import { ExportTemplateButton } from "./lifecycle/export-template"
import { TemplateUpdateBanner } from "./lifecycle/template-update"
import { LifecycleStrip } from "./lifecycle"
import { StepBasics, StepKnowledge } from "./wizard/step-basics"
import { StepBehavior, StepGuard } from "./wizard/step-behavior"
import { StepCapabilities } from "./wizard/step-capabilities"
import { StepTry, Summary } from "./wizard/step-try"
import { FIELD_NAMES, BLANK, fromTemplate, fromAssistant, definitionOf } from "./wizard/values"

/**
 * Adım adım asistan formu (docs/10 › Asistanlar, 1.10.4). Oluşturma ve düzenleme aynı akış; adım URL'de.
 * Sağda canlı özet; son adımda kaydetmeden deneme (oluşturmada önizleme ucu, düzenlemede taslak).
 */
type WizardProps = {
  assistant?: Assistant
  initialTemplate?: string
  step: number
  onStep: (index: number) => void
  canManage: boolean
  /** Kalıcı silme yalnızca kurum sahibinde (AR K1) */
  isOwner?: boolean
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
  /** Kurumun talimat sınırı (/tenants/me limits.assistant_prompt_max_chars; rota verir) */
  promptMax?: number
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
  isOwner = false,
  guard,
  evaluation,
  openEvaluation,
  codeExecAvailable = true,
  browserAvailable = false,
  browserNoDomains = false,
  promptMax = PROMPT_MAX_DEFAULT,
  templates,
  onChangeStart,
}: WizardProps & { templates: Template[] }) {
  const editing = !!assistant
  const navigate = useNavigate()
  const { t } = useTranslation()
  const create = useCreateAssistant()
  const update = useUpdateAssistant()
  const setAvatar = useSetAssistantAvatar()
  const setAccess = useSetAssistantAccess()
  const uploadAvatar = useUploadAssistantAvatar()
  const resetAvatar = useResetAssistantAvatar()
  // Yeni asistanda avatar seçimi bekler; oluşturulunca uygulanır (ADR-039)
  const [pendingAvatar, setPendingAvatar] = useState<{ preset?: string; file?: File } | null>(null)
  const avatarBusy = setAvatar.isPending || uploadAvatar.isPending || resetAvatar.isPending
  const avatarError = setAvatar.error ?? uploadAvatar.error ?? resetAvatar.error
  const [reached, setReached] = useState(editing ? WIZARD_STEPS.length - 1 : step)

  const template = templates.find((x) => x.slug === initialTemplate)
  // Yeni asistan taslağı sekmede kalır: başka sayfaya gidip dönünce form kaldığı yerden (düzenlemede sayfa uyarır)
  const draftKey = assistant ? undefined : `sihirbaz:yeni:${initialTemplate || "bos"}`
  const base: WizardValues = assistant
    ? fromAssistant(assistant)
    : {
        template_slug: "",
        name: template?.name ?? "",
        description: "",
        allowed_groups: "",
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
        voice: VOICE_OFF,
        api_write: "off",
        api_auto_tools: [],
        delegates: [],
        stream: true,
        model: "strong",
        temperature: 0.2,
        max_tool_calls: 8,
        output_format: "markdown",
        system_prompt: "",
        ...(template ? fromTemplate(template) : BLANK),
      }
  const defaults: WizardValues = draftKey ? { ...base, ...readSession<Partial<WizardValues>>(draftKey, {}) } : base
  const resolver = useMemo(() => zodResolver(wizardSchemaFor(promptMax)), [promptMax])
  const form = useForm<WizardValues>({
    resolver,
    defaultValues: defaults,
    mode: "onSubmit",
    reValidateMode: "onChange",
  })
  const values = useWatch({ control: form.control }) as WizardValues
  const { isDirty } = form.formState
  const pending = create.isPending || update.isPending
  useEffect(() => {
    if (draftKey && isDirty) writeSession(draftKey, values)
  }, [draftKey, isDirty, values])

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
              definition: definitionOf(v),
              collection_ids: v.collection_ids,
            },
          })
          const groups = parseGroups(v.allowed_groups)
          // Erişim tanımın parçası değil (AY): değiştiyse ayrı uçla, yayın beklemeden geçerli
          const final =
            groups.join(",") !== (saved.allowed_groups ?? []).join(",")
              ? await setAccess.mutateAsync({ id: saved.id, groups })
              : saved
          toast.success(t("“{{name}}” taslağı kaydedildi; yayınlayınca kanallara geçer.", { name: saved.name }))
          form.reset(fromAssistant(final))
        } else {
          const created = await create.mutateAsync({
            template_slug: v.template_slug || null,
            name: v.name,
            description: v.description || null,
            collection_ids: v.collection_ids,
            definition: definitionOf(v),
          })
          const groups = parseGroups(v.allowed_groups)
          if (groups.length) await setAccess.mutateAsync({ id: created.id, groups })
          if (pendingAvatar?.preset) await setAvatar.mutateAsync({ id: created.id, preset: pendingAvatar.preset })
          else if (pendingAvatar?.file) await uploadAvatar.mutateAsync({ id: created.id, file: pendingAvatar.file })
          if (draftKey) clearSession(draftKey)
          toast.success(t("“{{name}}” taslak olarak oluşturuldu; dene ve yayınla.", { name: created.name }))
          await navigate({
            to: "/assistants/$assistantId",
            params: { assistantId: created.id },
            search: { step: "try" },
          })
        }
      } catch (error) {
        applyServerError(form, error, { tool_limit_reached: "tools", assistant_limit_reached: "name" }, FIELD_NAMES)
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
          className="inline-flex w-fit items-center gap-1 text-[13px] text-muted-foreground underline-offset-4 hover:underline"
        >
          <ArrowLeftIcon aria-hidden className="size-3.5" /> {t("Asistanlar")}
        </Link>
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <h1 className="text-2xl leading-tight font-semibold tracking-tight sm:text-[28px]">
              {editing ? assistant.name : t("Yeni asistan")}
            </h1>
            <p className="mt-1 text-muted-foreground">
              {editing
                ? t("Ayarları adım adım düzenle; kaydetmeden önce dene.")
                : t("Altı adımda kendi asistanını kur.")}
            </p>
          </div>
          {editing && canManage && (
            <div className="flex flex-wrap items-center gap-2">
              {!assistant.archived_at && <ExportTemplateButton id={assistant.id} slug={assistant.slug} />}
              <ArchiveControls
                assistant={assistant}
                isOwner={isOwner}
                onDeleted={() => navigate({ to: "/assistants" })}
              />
            </div>
          )}
        </div>
        {editing && assistant.archived_at && (
          <p role="status" className="rounded-lg border border-warning/30 bg-warning/5 px-3 py-2 text-sm">
            {t("Bu asistan arşivde: sohbette, API'de, gömülü pencerede ve görevlerde çalışmaz. Konuşmaları okunur.")}
          </p>
        )}
        {editing && canManage && (
          <TemplateUpdateBanner
            assistant={assistant}
            formDirty={isDirty}
            onApplied={(updated) => form.reset(fromAssistant(updated))}
          />
        )}
        {editing && <LifecycleStrip assistant={assistant} canManage={canManage} formDirty={isDirty} />}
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
              evaluation={evaluation}
              openEvaluation={openEvaluation}
            />
          )}
          {form.formState.errors.root && (
            <p role="alert" className="text-sm text-destructive">
              {form.formState.errors.root.message}
            </p>
          )}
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
              <span className="text-[13px] text-muted-foreground" aria-live="polite">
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
