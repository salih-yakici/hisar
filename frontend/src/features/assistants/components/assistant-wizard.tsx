import { useState, type FormEvent, type ReactNode } from "react"
import { Controller, useForm, useWatch, type UseFormReturn } from "react-hook-form"
import { zodResolver } from "@hookform/resolvers/zod"
import { Link, useNavigate } from "@tanstack/react-router"
import {
  ArrowLeftIcon,
  ArrowRightIcon,
  CheckIcon,
  ChevronDownIcon,
  FlaskConicalIcon,
  PlusIcon,
  MessageSquareIcon,
  PlugIcon,
  SparklesIcon,
  TerminalIcon,
  UsersIcon,
  WrenchIcon,
  type LucideIcon,
} from "lucide-react"
import { Trans, useTranslation } from "react-i18next"
import { AssistantArt } from "@/components/shared/assistant-art"
import { AssistantAvatar } from "@/components/shared/assistant-avatar"
import { AvatarPicker } from "./avatar-picker"
import { EmbedPreview } from "./embed-preview"
import { toast } from "sonner"
import { cn } from "cn"

import { CodeBlock } from "@/components/shared/code-block"
import { FormField } from "@/components/shared/form-field"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { StatusBadge } from "@/components/shared/status-badge"
import { Stepper } from "@/components/shared/stepper"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { Switch } from "@/components/ui/switch"
import { Textarea } from "@/components/ui/textarea"
import { useModelNames } from "@/hooks/use-models"
import { PUBLIC_API_URL } from "@/lib/config"
import { applyServerError } from "@/lib/form-errors"
import {
  useAssistants,
  useCatalog,
  useCollectionChoices,
  useCreateAssistant,
  useResetAssistantAvatar,
  useSetAssistantAvatar,
  useUploadAssistantAvatar,
  useMcpConnections,
  useSkills,
  useUpdateAssistant,
} from "../hooks/use-assistants"
import { WIZARD_STEPS, wizardSchema, type WizardValues } from "../schemas"
import { MODELS, TOOLS } from "../tools"
import type { Assistant, AssistantDraft, Definition, Template } from "../types"
import { CollectionPicker } from "./collection-picker"
import { DeleteAssistantButton } from "./delete-assistant-dialog"
import { EmbedPanel } from "./embed-panel"
import { LifecycleStrip, VersionsPanel } from "./lifecycle"

const FIELD_NAMES = Object.keys(wizardSchema.shape) as (keyof WizardValues)[]

/** Boş asistan (şablonsuz): araçsız, genel bir talimatla başlar; hepsi sonraki adımlarda değişir. */
const BLANK: Partial<WizardValues> = {
  template_slug: "",
  tools: [],
  skills: [],
  stream: true,
  model: "strong",
  temperature: 0.2,
  output_format: "markdown",
  system_prompt:
    "Sen kurumun asistanısın. Sorulara kısa, doğru ve Türkçe cevap ver. Bilmediğin ya da araçlardan gelmeyen bilgiyi uydurma.",
}

function fromTemplate(t: Template): Partial<WizardValues> {
  const d = t.definition
  return {
    template_slug: t.slug,
    tools: d.tools,
    skills: d.skills ?? [],
    mcp: [],
    mcp_write: false,
    stream: d.stream ?? true,
    model: d.model,
    temperature: d.temperature ?? 0.2,
    output_format: d.output_format ?? "markdown",
    system_prompt: d.system_prompt,
  }
}

function fromAssistant(a: Assistant): WizardValues {
  const d = a.definition
  return {
    template_slug: a.template_slug ?? "",
    name: a.name,
    description: a.description ?? "",
    collection_ids: a.collection_ids,
    tools: d.tools,
    skills: d.skills ?? [],
    mcp: d.mcp ?? [],
    mcp_write: d.mcp_write ?? false,
    code_exec: d.code_exec ?? false,
    code_network: d.code_network ?? false,
    api_write: d.api_write ?? "off",
    api_auto_tools: d.api_auto_tools ?? [],
    delegates: d.delegates ?? [],
    stream: d.stream ?? true,
    model: d.model,
    temperature: d.temperature ?? 0.2,
    output_format: d.output_format ?? "markdown",
    system_prompt: d.system_prompt,
  }
}

function definitionOf(v: WizardValues, base?: Definition): Definition {
  return {
    max_tool_calls: base?.max_tool_calls ?? 8,
    model: v.model,
    system_prompt: v.system_prompt.trim(),
    tools: v.tools,
    skills: v.skills,
    mcp: v.mcp,
    mcp_write: v.mcp.length > 0 && v.mcp_write,
    code_exec: v.code_exec,
    code_network: v.code_exec && v.code_network,
    api_write: v.mcp.length > 0 && v.mcp_write ? v.api_write : "off",
    api_auto_tools: v.mcp.length > 0 && v.mcp_write && v.api_write === "auto" ? v.api_auto_tools : [],
    delegates: v.delegates,
    stream: v.stream,
    temperature: v.temperature,
    output_format: v.output_format,
  }
}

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
  /** "Koruma" adımının içeriği (koruma kuralları özeti); rota katmanı verir — özellikler birbirini import etmez */
  guard?: ReactNode
  /** "Dene ve yayınla" adımındaki değerlendirme sekmesi (rota katmanı verir); taslak: kaydedilmemiş ayarlar */
  evaluation?: (draft: AssistantDraft | null) => ReactNode
  /** Son adım değerlendirme sekmesiyle açılsın (istatistikten "Adaylara bak") */
  openEvaluation?: boolean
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
  guard,
  evaluation,
  openEvaluation,
  templates,
}: WizardProps & { templates: Template[] }) {
  const editing = !!assistant
  const navigate = useNavigate()
  const { t } = useTranslation()
  const create = useCreateAssistant()
  const update = useUpdateAssistant()
  const setAvatar = useSetAssistantAvatar()
  const uploadAvatar = useUploadAssistantAvatar()
  const resetAvatar = useResetAssistantAvatar()
  // Yeni asistanda avatar seçimi bekler; oluşturulunca uygulanır (ADR-039)
  const [pendingAvatar, setPendingAvatar] = useState<{ preset?: string; file?: File } | null>(null)
  const avatarBusy = setAvatar.isPending || uploadAvatar.isPending || resetAvatar.isPending
  const avatarError = setAvatar.error ?? uploadAvatar.error ?? resetAvatar.error
  const [reached, setReached] = useState(editing ? WIZARD_STEPS.length - 1 : step)

  const template = templates.find((x) => x.slug === initialTemplate)
  const defaults: WizardValues = assistant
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
        api_write: "off",
        api_auto_tools: [],
        delegates: [],
        stream: true,
        model: "strong",
        temperature: 0.2,
        output_format: "markdown",
        system_prompt: "",
        ...(template ? fromTemplate(template) : BLANK),
      }
  const form = useForm<WizardValues>({
    resolver: zodResolver(wizardSchema),
    defaultValues: defaults,
    mode: "onSubmit",
    reValidateMode: "onChange",
  })
  const values = useWatch({ control: form.control }) as WizardValues
  const { isDirty } = form.formState
  const pending = create.isPending || update.isPending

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
              definition: definitionOf(v, assistant.definition),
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
            definition: definitionOf(v),
          })
          if (pendingAvatar?.preset) await setAvatar.mutateAsync({ id: created.id, preset: pendingAvatar.preset })
          else if (pendingAvatar?.file) await uploadAvatar.mutateAsync({ id: created.id, file: pendingAvatar.file })
          toast.success(t("“{{name}}” taslak olarak oluşturuldu; dene ve yayınla.", { name: created.name }))
          await navigate({
            to: "/asistanlar/$assistantId",
            params: { assistantId: created.id },
            search: { adim: "dene" },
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
      <div className="flex flex-col gap-3">
        <Link
          to="/asistanlar"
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
            <DeleteAssistantButton assistant={assistant} onDeleted={() => navigate({ to: "/asistanlar" })} />
          )}
        </div>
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
          {step === 2 && <StepCapabilities form={form} self={assistant?.slug} />}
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

type Form = UseFormReturn<WizardValues>

function StepBasics({
  form,
  editing,
  templates,
  avatar,
}: {
  form: Form
  editing: boolean
  templates: Template[]
  avatar?: ReactNode
}) {
  const { errors } = form.formState
  const selected = useWatch({ control: form.control, name: "template_slug" })
  const { t } = useTranslation()
  return (
    <>
      <StepHead
        title={t("Temel bilgiler")}
        body={t("İstersen bir şablonla başla ya da boş asistanla kendin kur; adı ve açıklamayı sen belirle.")}
      />
      {!editing && (
        <div className="flex flex-col gap-2">
          <span className="text-sm leading-none font-medium">{t("Başlangıç (isteğe bağlı)")}</span>
          <div className="grid gap-3 sm:grid-cols-3" role="radiogroup" aria-label={t("Başlangıç seçimi")}>
            <button
              type="button"
              role="radio"
              aria-checked={selected === ""}
              onClick={() => form.reset({ ...form.getValues(), ...BLANK }, { keepDirty: true })}
              className={cn(
                "flex flex-col overflow-hidden rounded-lg border border-dashed text-left transition-[border-color,box-shadow] duration-150 outline-none focus-visible:ring-3 focus-visible:ring-ring/50",
                selected === "" ? "border-primary shadow-md ring-1 ring-primary" : "hover:border-border-strong"
              )}
            >
              <span className="flex h-14 items-center justify-center bg-secondary/60 text-muted-foreground">
                <PlusIcon aria-hidden className="size-5" />
              </span>
              <span className="flex flex-col gap-0.5 p-3">
                <span className="flex items-center gap-1.5 text-sm font-medium">
                  {selected === "" && <CheckIcon aria-hidden className="size-4 text-primary" />}
                  {t("Boş asistan")}
                </span>
                <span className="line-clamp-2 text-xs text-muted-foreground">
                  {t("Şablonsuz başla: araçları, bağlı sistemleri ve talimatı sen seç.")}
                </span>
              </span>
            </button>
            {templates.map((tpl) => {
              const active = selected === tpl.slug
              return (
                <button
                  key={tpl.slug}
                  type="button"
                  role="radio"
                  aria-checked={active}
                  onClick={() => {
                    const name = form.getValues("name")
                    form.reset(
                      { ...form.getValues(), ...fromTemplate(tpl), name: name || tpl.name },
                      { keepDirty: true }
                    )
                  }}
                  className={cn(
                    "flex flex-col overflow-hidden rounded-lg border text-left transition-[border-color,box-shadow] duration-150 outline-none focus-visible:ring-3 focus-visible:ring-ring/50",
                    active ? "border-primary shadow-md ring-1 ring-primary" : "hover:border-border-strong"
                  )}
                >
                  <span className="h-14">
                    <AssistantArt seed={`sablon-${tpl.slug}`} />
                  </span>
                  <span className="flex flex-col gap-0.5 p-3">
                    <span className="flex items-center gap-1.5 text-sm font-medium">
                      {active && <CheckIcon aria-hidden className="size-4 text-primary" />}
                      {tpl.name}
                    </span>
                    <span className="line-clamp-2 text-xs text-muted-foreground">{tpl.description}</span>
                  </span>
                </button>
              )
            })}
          </div>
        </div>
      )}
      <FormField id="wz-name" label={t("Asistanın adı")} error={errors.name?.message}>
        {(aria) => <Input id="wz-name" autoComplete="off" {...aria} {...form.register("name")} />}
      </FormField>
      <FormField
        id="wz-desc"
        label={t("Açıklama (isteğe bağlı)")}
        error={errors.description?.message}
        help={t("Asistanlar listesinde ve kartta görünür.")}
      >
        {(aria) => <Textarea id="wz-desc" rows={2} {...aria} {...form.register("description")} />}
      </FormField>
      {avatar}
    </>
  )
}

function StepKnowledge({ form }: { form: Form }) {
  const collections = useCollectionChoices()
  const { t } = useTranslation()
  return (
    <>
      <StepHead
        title={t("Bilgi tabanı")}
        body={t(
          "Asistan cevap verirken bu koleksiyonlarda arar. API'den gelen istek bağlı koleksiyonların hepsinde arar; portalda her kullanıcı yalnızca kendi gruplarının gördüğünde."
        )}
      />
      {collections.isPending ? (
        <LoadingSkeleton rows={2} />
      ) : (
        <Controller
          control={form.control}
          name="collection_ids"
          render={({ field }) => (
            <CollectionPicker collections={collections.data ?? []} value={field.value} onChange={field.onChange} />
          )}
        />
      )}
    </>
  )
}

function StepCapabilities({ form, self }: { form: Form; self?: string }) {
  const skills = useSkills()
  const { errors } = form.formState
  const { t } = useTranslation()
  const tools = useWatch({ control: form.control, name: "tools" })
  const chosenSkills = useWatch({ control: form.control, name: "skills" })
  const chosenMcp = useWatch({ control: form.control, name: "mcp" })
  const connections = useMcpConnections()
  // Bağlantı kartının önerdiği skill'ler (ADR-045): seçili bağlantılar → katalog kartı → önerilen
  const cards = new Set(
    (connections.data ?? []).filter((c) => chosenMcp.includes(c.slug)).map((c) => c.catalog_slug ?? "")
  )
  const suggested = (s: { suggested_for: string[] }) => s.suggested_for.some((c) => cards.has(c))
  const all = [...(skills.data ?? [])].sort((a, b) => Number(suggested(b)) - Number(suggested(a)))
  const groups = [
    {
      kind: "gorev",
      title: t("Görev"),
      help: t("Bir işin nasıl yapılacağı; asistan gerektiğinde yükler."),
      list: all.filter((s) => s.kind === "gorev"),
    },
    {
      kind: "bicim",
      title: t("Biçim"),
      help: t("Üslup yönergesi; talimata her zaman eklenir."),
      list: all.filter((s) => s.kind === "bicim"),
    },
  ]
  const known = new Set(all.map((s) => s.slug))
  const missing = skills.isSuccess ? chosenSkills.filter((s) => !known.has(s)) : []
  return (
    <>
      <StepHead
        title={t("Yetenekler")}
        body={t("Araçlar asistanın yapabildikleri; skill'ler nasıl cevap vereceğini belirleyen hazır yönergeler.")}
      />
      <CapabilitySection
        id="yetenek-arac"
        icon={WrenchIcon}
        title={t("Araçlar")}
        selected={tools.length}
        total={TOOLS.length}
        error={errors.tools?.message}
      >
        <Controller
          control={form.control}
          name="tools"
          render={({ field }) => (
            <div className="grid gap-2 sm:grid-cols-2">
              {TOOLS.map((tool) => (
                <ToggleCard
                  key={tool.name}
                  checked={field.value.includes(tool.name)}
                  onChange={(on) =>
                    field.onChange(on ? [...field.value, tool.name] : field.value.filter((v) => v !== tool.name))
                  }
                  title={t(tool.label)}
                  body={t(tool.help)}
                />
              ))}
            </div>
          )}
        />
      </CapabilitySection>
      <CapabilitySection
        id="yetenek-skill"
        icon={SparklesIcon}
        title={t("Skill'ler")}
        selected={chosenSkills.length}
        total={skills.data?.length}
        error={errors.skills?.message}
      >
        {skills.isPending ? (
          <LoadingSkeleton rows={2} />
        ) : (
          <Controller
            control={form.control}
            name="skills"
            render={({ field }) => (
              <div className="flex flex-col gap-4">
                {missing.length > 0 && (
                  <p role="alert" className="flex flex-wrap items-center gap-2 text-[13px] text-destructive">
                    {t("Artık bulunmayan skill seçili: {{names}}.", { names: missing.join(", ") })}
                    <Button
                      type="button"
                      size="sm"
                      variant="outline"
                      onClick={() => field.onChange(field.value.filter((v) => known.has(v)))}
                    >
                      {t("Seçimden çıkar")}
                    </Button>
                  </p>
                )}
                {groups
                  .filter((g) => g.list.length > 0)
                  .map((g) => (
                    <div key={g.kind} className="flex flex-col gap-2">
                      <span className="flex flex-wrap items-baseline gap-2">
                        <span className="font-mono text-[11px] font-medium tracking-widest text-muted-foreground uppercase">
                          {g.title}
                        </span>
                        <span className="text-xs text-muted-foreground">{g.help}</span>
                      </span>
                      <div className="grid gap-2 sm:grid-cols-2">
                        {g.list.map((s) => (
                          <ToggleCard
                            key={s.slug}
                            checked={field.value.includes(s.slug)}
                            onChange={(on) =>
                              field.onChange(on ? [...field.value, s.slug] : field.value.filter((v) => v !== s.slug))
                            }
                            title={s.name}
                            body={s.description}
                            badges={
                              <>
                                {suggested(s) && <StatusBadge tone="success">{t("Önerilen")}</StatusBadge>}
                                {s.source === "kurum" && (
                                  <StatusBadge tone="neutral">
                                    {t("Kurum · v{{version}}", { version: s.version })}
                                  </StatusBadge>
                                )}
                              </>
                            }
                          />
                        ))}
                      </div>
                    </div>
                  ))}
                <p className="text-xs text-muted-foreground">
                  {t("Kurumuna özel skill'leri Skill'ler sayfasında yazıp yayınlarsın.")}
                </p>
              </div>
            )}
          />
        )}
      </CapabilitySection>
      <McpPicker form={form} />
      <CodeExecCard form={form} />
      <DelegatesCard form={form} self={self} />
    </>
  )
}

/**
 * Bağlı sistemler (ADR-021): onaylı ve en az bir aracı açık bağlantılar. Seçilenlerde onaylı yazma aracı varsa
 * "Onaylı yazma" anahtarı (ADR-040): açıksa asistan yazma araçlarını sohbette kullanıcı onayıyla çalıştırır.
 */
function McpPicker({ form }: { form: Form }) {
  const connections = useMcpConnections()
  const { t } = useTranslation()
  const usable = (connections.data ?? []).filter(
    (c) => c.status === "approved" && (c.enabled_tools.length > 0 || (c.write_tools?.length ?? 0) > 0)
  )
  const chosen = useWatch({ control: form.control, name: "mcp" })
  const writeTools = usable.filter((c) => chosen.includes(c.slug)).flatMap((c) => c.write_tools ?? [])
  // Çok bağlantılı kurum (ADR-048): arama + seçilenler üstte
  const [query, setQuery] = useState("")
  const q = query.trim().toLocaleLowerCase("tr")
  const shown = [...usable]
    .filter(
      (c) =>
        !q ||
        chosen.includes(c.slug) ||
        [c.name, ...c.enabled_tools, ...(c.write_tools ?? [])].some((x) => x.toLocaleLowerCase("tr").includes(q))
    )
    .sort((a, b) => Number(chosen.includes(b.slug)) - Number(chosen.includes(a.slug)))
  return (
    <CapabilitySection
      id="yetenek-mcp"
      icon={PlugIcon}
      title={t("Bağlı sistemler (MCP)")}
      selected={chosen.length}
      total={connections.isPending ? undefined : usable.length}
      error={form.formState.errors.mcp?.message}
    >
      {connections.isPending ? (
        <LoadingSkeleton rows={1} />
      ) : usable.length === 0 ? (
        <p className="text-sm text-muted-foreground">
          <Trans
            i18nKey="Onaylı bir MCP bağlantın yok. <link>MCP ekranından</link> İK, ERP gibi sistemlerini bağla; asistan canlı veriyle cevap versin."
            components={{ link: <Link to="/mcp" className="text-primary underline-offset-2 hover:underline" /> }}
          />
        </p>
      ) : (
        <Controller
          control={form.control}
          name="mcp"
          render={({ field }) => (
            <div className="flex flex-col gap-3">
              {usable.length > 6 && (
                <Input
                  type="search"
                  aria-label={t("Bağlı sistemlerde ara")}
                  placeholder={t("Sistem ya da araç adıyla ara")}
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                />
              )}
              <p className="text-xs text-muted-foreground">
                {t(
                  "Birden çok sistem seçebilirsin: asistan her soruda yalnızca soruyla ilgili araçları görür, gerekirse diğerlerini kendisi arar."
                )}
              </p>
              <div className="grid gap-2 sm:grid-cols-2">
                {shown.map((c) => (
                  <ToggleCard
                    key={c.slug}
                    checked={field.value.includes(c.slug)}
                    onChange={(on) =>
                      field.onChange(on ? [...field.value, c.slug] : field.value.filter((v) => v !== c.slug))
                    }
                    title={c.name}
                    body={[
                      c.enabled_tools.length &&
                        t("{{count}} okuma aracı: {{tools}}", {
                          count: c.enabled_tools.length,
                          tools: c.enabled_tools.join(", "),
                        }),
                      c.write_tools?.length &&
                        t("{{count}} onaylı yazma aracı: {{tools}}", {
                          count: c.write_tools.length,
                          tools: c.write_tools.join(", "),
                        }),
                    ]
                      .filter(Boolean)
                      .join(" · ")}
                  />
                ))}
              </div>
            </div>
          )}
        />
      )}
      {writeTools.length > 0 && (
        <Controller
          control={form.control}
          name="mcp_write"
          render={({ field }) => (
            <div className="mt-4 flex items-start justify-between gap-4 rounded-lg border border-warning/30 bg-warning/5 p-3">
              <div className="flex min-w-0 flex-col gap-1">
                <label htmlFor="wz-mcp-yazma" className="text-sm font-medium">
                  {t("Onaylı yazma")}
                </label>
                <p id="wz-mcp-yazma-aciklama" className="text-[13px] break-words text-muted-foreground">
                  {t(
                    "Asistan şu araçlarla değişiklik yapabilir: {{tools}}. Her işlemden önce sohbette ne yapacağını gösterir; kullanıcı onaylamazsa hiçbir şey yazılmaz. API'de aşağıdaki seçimle, gömülü pencerede Sitene göm ayarıyla açılır.",
                    { tools: writeTools.join(", ") }
                  )}
                </p>
              </div>
              <Switch
                id="wz-mcp-yazma"
                aria-describedby="wz-mcp-yazma-aciklama"
                checked={field.value}
                onCheckedChange={field.onChange}
              />
            </div>
          )}
        />
      )}
      {writeTools.length > 0 && <ApiWritePicker form={form} writeTools={writeTools} />}
    </CapabilitySection>
  )
}

/** API'de yazma (ADR-046): onaylı yazma açıkken, uygulamanın API'den çağırdığı asistan için ayrı karar. */
function ApiWritePicker({ form, writeTools }: { form: Form; writeTools: string[] }) {
  const { t } = useTranslation()
  const enabled = useWatch({ control: form.control, name: "mcp_write" })
  const mode = useWatch({ control: form.control, name: "api_write" })
  if (!enabled) return null
  const options = [
    { value: "off" as const, label: t("Kapalı"), help: t("API'den çağrıldığında yazma araçları verilmez.") },
    {
      value: "approve" as const,
      label: t("Onaylı"),
      help: t("Çalıştırma durur, uygulaman işlemi onaylar ya da reddeder (requires_action)."),
    },
    {
      value: "auto" as const,
      label: t("Listede otomatik"),
      help: t("Seçtiğin araçlar onaysız çalışır; diğerleri onay ister. Her işlem denetim kaydına yazılır."),
    },
  ]
  return (
    <fieldset className="mt-3 flex flex-col gap-2 rounded-lg border p-3">
      <legend className="px-1 text-sm font-medium">{t("API'de yazma")}</legend>
      <Controller
        control={form.control}
        name="api_write"
        render={({ field }) => (
          <div className="grid gap-2 sm:grid-cols-3" role="radiogroup" aria-label={t("API'de yazma")}>
            {options.map((o) => (
              <label
                key={o.value}
                className={cn(
                  "flex cursor-pointer flex-col gap-0.5 rounded-md border p-2 text-sm has-[:focus-visible]:ring-3 has-[:focus-visible]:ring-ring/50",
                  field.value === o.value ? "border-primary/50 bg-primary/5" : "hover:border-border-strong"
                )}
              >
                <span className="flex items-center gap-2 font-medium">
                  <input
                    type="radio"
                    name="api_write"
                    className="accent-[var(--primary)]"
                    checked={field.value === o.value}
                    onChange={() => field.onChange(o.value)}
                  />
                  {o.label}
                </span>
                <span className="text-xs text-muted-foreground">{o.help}</span>
              </label>
            ))}
          </div>
        )}
      />
      {mode === "auto" && (
        <Controller
          control={form.control}
          name="api_auto_tools"
          render={({ field }) => (
            <div className="flex flex-col gap-1.5">
              <span className="text-[13px] text-warning">
                {t(
                  "Otomatik araçlar insan onayı olmadan dış sistemde değişiklik yapar; yalnızca düşük riskli olanları seç."
                )}
              </span>
              <div className="flex flex-wrap gap-3">
                {writeTools.map((tool) => (
                  <label key={tool} className="flex items-center gap-2 font-mono text-[13px]">
                    <input
                      type="checkbox"
                      className="accent-[var(--primary)]"
                      checked={field.value.includes(tool)}
                      onChange={(e) =>
                        field.onChange(
                          e.target.checked ? [...field.value, tool] : field.value.filter((x) => x !== tool)
                        )
                      }
                    />
                    {tool}
                  </label>
                ))}
              </div>
              {form.formState.errors.api_auto_tools?.message && (
                <p role="alert" className="text-xs text-destructive">
                  {t(form.formState.errors.api_auto_tools.message)}
                </p>
              )}
            </div>
          )}
        />
      )}
    </fieldset>
  )
}

/** Kod çalıştırma (ADR-042): sandbox'ta Python / bash, dosya üretimi; ağsız ve yalıtılmış. */
function CodeExecCard({ form }: { form: Form }) {
  const { t } = useTranslation()
  const skills = useSkills()
  const chosen = useWatch({ control: form.control, name: "skills" })
  const enabled = useWatch({ control: form.control, name: "code_exec" })
  const scripted = (skills.data ?? []).filter(
    (s) => chosen.includes(s.slug) && s.files.some((f) => /\.(py|sh|js|ts)$/.test(f))
  )
  return (
    <Controller
      control={form.control}
      name="code_exec"
      render={({ field }) => (
        <div className="flex flex-col gap-2 rounded-lg border p-4">
          <div className="flex items-start justify-between gap-4">
            <div className="flex min-w-0 items-start gap-3">
              <span className="flex size-9 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary">
                <TerminalIcon aria-hidden className="size-4" />
              </span>
              <div className="flex min-w-0 flex-col gap-1">
                <label htmlFor="wz-kod" className="text-sm font-medium">
                  {t("Kod çalıştırma (sandbox)")}
                </label>
                <p id="wz-kod-aciklama" className="text-[13px] break-words text-muted-foreground">
                  {t(
                    "Asistan hesap ve veri işlemeyi kodla yapar; eklenen Excel / CSV dosyalarını işler, Excel, PDF ve grafik üretip indirme olarak verir. Kod yalıtılmış, ağsız bir ortamda çalışır; veri binadan çıkmaz. Portal sohbetinde, önizlemede, API'de ve gömülü pencerede çalışır."
                  )}
                </p>
              </div>
            </div>
            <Switch
              id="wz-kod"
              aria-describedby="wz-kod-aciklama"
              checked={field.value}
              onCheckedChange={field.onChange}
            />
          </div>
          {enabled && <NetworkSwitch form={form} />}
          {!enabled && scripted.length > 0 && (
            <p role="alert" className="text-[13px] text-warning">
              {t("Seçili skill betik içeriyor ({{names}}); betiklerin çalışması için kod çalıştırmayı aç.", {
                names: scripted.map((s) => s.name).join(", "),
              })}
            </p>
          )}
        </div>
      )}
    />
  )
}

/** Sandbox ağ çıkışı (ADR-053): kurumun izin listesindeki alanlara HTTPS; liste Koruma sayfasında. */
function NetworkSwitch({ form }: { form: Form }) {
  const { t } = useTranslation()
  return (
    <Controller
      control={form.control}
      name="code_network"
      render={({ field }) => (
        <div className="mt-1 flex items-start justify-between gap-4 border-t pt-3">
          <div className="flex min-w-0 flex-col gap-1">
            <label htmlFor="wz-kod-ag" className="text-sm font-medium">
              {t("İnternete çıkabilir")}
            </label>
            <p id="wz-kod-ag-aciklama" className="text-[13px] break-words text-muted-foreground">
              {t(
                "Kod yalnızca kurumunun izin verdiği alan adlarına HTTPS ile bağlanabilir (Koruma › Kod çalıştırmada internet erişimi). Liste boşsa bu ayar etkisizdir."
              )}
            </p>
          </div>
          <Switch
            id="wz-kod-ag"
            aria-describedby="wz-kod-ag-aciklama"
            checked={field.value}
            onCheckedChange={field.onChange}
          />
        </div>
      )}
    />
  )
}

/**
 * Diğer asistanlar (ADR-047, ADR-054): kurumun yayınlanmış başka asistanlarına soru sorar ya da iş verir (asistan
 * araç olarak). Alt asistanın yazma işlemi bu sohbette onaya gelir; alt asistanın da alt asistanı olabilir (en çok
 * iki seviye); aynı turda birden çok asistana sorulabilir. Harcama aynı anahtara.
 */
function DelegatesCard({ form, self }: { form: Form; self?: string }) {
  const { t } = useTranslation()
  const assistants = useAssistants()
  const chosen = useWatch({ control: form.control, name: "delegates" })
  const options = (assistants.data ?? []).filter((a) => a.slug !== self && a.published_version != null)
  const error = form.formState.errors.delegates
  const message = error?.message ?? (Array.isArray(error) ? error.find(Boolean)?.when?.message : undefined)
  return (
    <CapabilitySection
      id="wz-alt-asistan"
      icon={UsersIcon}
      title={t("Diğer asistanlar")}
      selected={chosen.length}
      total={options.length}
      error={message ? t(message) : undefined}
    >
      <Controller
        control={form.control}
        name="delegates"
        render={({ field }) => (
          <div className="flex flex-col gap-3">
            <p className="text-[13px] text-muted-foreground">
              {t(
                "Asistan, gerektiğinde kurumunun başka bir asistanına soru sorar ya da iş verir ve cevabını kullanır (ör. İK asistanı politika sorularını Politika asistanına sorar). Birden çok asistana aynı anda sorabilir. Alt asistanın yazma işlemleri bu sohbette senin onayına gelir; alt asistan da kendi alt asistanlarına sorabilir (en çok iki seviye). En fazla 3."
              )}
            </p>
            {options.length === 0 ? (
              <p className="text-[13px] text-muted-foreground">{t("Seçilebilecek yayınlanmış başka asistan yok.")}</p>
            ) : (
              <ul className="flex flex-col gap-2">
                {options.map((a) => {
                  const index = field.value.findIndex((d) => d.assistant === a.slug)
                  const on = index >= 0
                  return (
                    <li key={a.slug} className="flex flex-col gap-2 rounded-lg border p-3">
                      <label className="flex items-center gap-2 text-sm font-medium">
                        <input
                          type="checkbox"
                          className="size-4 shrink-0 accent-[var(--primary)]"
                          checked={on}
                          disabled={!on && field.value.length >= 3}
                          onChange={(e) =>
                            field.onChange(
                              e.target.checked
                                ? [...field.value, { assistant: a.slug, when: a.description ?? "" }]
                                : field.value.filter((d) => d.assistant !== a.slug)
                            )
                          }
                        />
                        {a.name}
                      </label>
                      <DelegateFacts assistant={a} self={self} />
                      {on && (
                        <div className="flex flex-col gap-1 pl-6">
                          <label htmlFor={`wz-alt-${a.slug}`} className="text-xs text-muted-foreground">
                            {t("Ne zaman sorulsun?")}
                          </label>
                          <Input
                            id={`wz-alt-${a.slug}`}
                            value={field.value[index].when}
                            maxLength={300}
                            placeholder={t("ör. İzin, yan haklar ve çalışma saatleri politikası soruları")}
                            onChange={(e) =>
                              field.onChange(
                                field.value.map((d, j) => (j === index ? { ...d, when: e.target.value } : d))
                              )
                            }
                          />
                        </div>
                      )}
                    </li>
                  )
                })}
              </ul>
            )}
          </div>
        )}
      />
    </CapabilitySection>
  )
}

/** Alt asistanın kendi yetenekleri (bilgi): onaylı yazma ve onun alt asistanları (ikinci seviye). */
function DelegateFacts({ assistant: a, self }: { assistant: { definition: Definition; name: string }; self?: string }) {
  const { t } = useTranslation()
  const own = (a.definition.delegates ?? []).map((d) => d.assistant).filter((s) => s !== self)
  const writes = !!a.definition.mcp_write && (a.definition.mcp ?? []).length > 0
  if (!own.length && !writes) return null
  return (
    <p className="pl-6 text-xs break-words text-muted-foreground">
      {[
        writes ? t("Onaylı yazma açık: yazma işlemleri onayına gelir") : null,
        own.length ? t("Kendi alt asistanları: {{names}}", { names: own.join(", ") }) : null,
      ]
        .filter(Boolean)
        .join(" · ")}
    </p>
  )
}

/**
 * Yetenekler adımında açılır kapanır grup: başlıkta ad ve seçili sayısı, tıklanınca seçenekler. Kapalı başlar;
 * hata varsa açılır (hata başlığın altında her zaman görünür).
 */
function CapabilitySection({
  id,
  icon: Icon,
  title,
  selected,
  total,
  error,
  children,
}: {
  id: string
  icon: LucideIcon
  title: string
  selected: number
  total?: number
  error?: string
  children: ReactNode
}) {
  const { t } = useTranslation()
  const [open, setOpen] = useState(false)
  const expanded = open || !!error
  return (
    <section className={cn("rounded-xl border bg-card", error && "border-destructive/50")}>
      <button
        type="button"
        id={`${id}-baslik`}
        aria-expanded={expanded}
        aria-controls={id}
        onClick={() => setOpen(!expanded)}
        className="flex w-full items-center gap-3 rounded-xl px-4 py-3 text-left outline-none hover:bg-accent/50 focus-visible:ring-3 focus-visible:ring-ring/50"
      >
        <span className="flex size-8 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary">
          <Icon aria-hidden className="size-4" />
        </span>
        <span className="flex min-w-0 flex-1 flex-col">
          <span className="text-sm font-medium">{title}</span>
          <span className="text-xs text-muted-foreground">
            {selected > 0
              ? total != null
                ? t("{{count}} / {{total}} seçili", { count: selected, total })
                : t("{{count}} seçili", { count: selected })
              : t("Seçili yok")}
          </span>
        </span>
        <ChevronDownIcon
          aria-hidden
          className={cn("size-4 shrink-0 text-muted-foreground transition-transform", expanded && "rotate-180")}
        />
      </button>
      {error && <p className="px-4 pb-2 text-xs text-destructive">{t(error)}</p>}
      <fieldset id={id} hidden={!expanded} className="border-t px-4 py-4">
        <legend className="sr-only">{title}</legend>
        {children}
      </fieldset>
    </section>
  )
}

function StepBehavior({ form, templates }: { form: Form; templates: Template[] }) {
  const { errors } = form.formState
  const model = useWatch({ control: form.control, name: "model" })
  const temperature = useWatch({ control: form.control, name: "temperature" })
  const slug = useWatch({ control: form.control, name: "template_slug" })
  const template = templates.find((x) => x.slug === slug)
  const { t } = useTranslation()
  const modelNames = useModelNames()
  return (
    <>
      <StepHead
        title={t("Davranış")}
        body={t("Model, yaratıcılık ve talimat. Talimat asistanın temel kurallarıdır.")}
      />
      <div className="grid gap-5 sm:grid-cols-2">
        <FormField
          id="wz-model"
          label={t("Model")}
          error={errors.model?.message}
          help={(() => {
            const help = MODELS.find((m) => m.value === model)?.help
            return help && t(help)
          })()}
        >
          {(aria) => (
            <NativeSelect id="wz-model" {...aria} {...form.register("model")}>
              {MODELS.map((m) => (
                <NativeSelectOption key={m.value} value={m.value}>
                  {modelNames[m.value] ? `${t(m.label)} · ${modelNames[m.value]}` : t(m.label)}
                </NativeSelectOption>
              ))}
            </NativeSelect>
          )}
        </FormField>
        <FormField
          id="wz-format"
          label={t("Çıktı biçimi")}
          error={errors.output_format?.message}
          help={t("Markdown: başlık, madde, tablo.")}
        >
          {(aria) => (
            <NativeSelect id="wz-format" {...aria} {...form.register("output_format")}>
              <NativeSelectOption value="markdown">{t("Biçimli (markdown)")}</NativeSelectOption>
              <NativeSelectOption value="text">{t("Düz metin")}</NativeSelectOption>
            </NativeSelect>
          )}
        </FormField>
      </div>
      <div className="flex flex-col gap-2">
        <label htmlFor="wz-temp" className="flex items-center justify-between text-sm font-medium">
          {t("Yaratıcılık")}
          <span className="font-mono text-xs text-muted-foreground tabular-nums">{temperature.toFixed(1)}</span>
        </label>
        <input
          id="wz-temp"
          type="range"
          min={0}
          max={1}
          step={0.1}
          className="w-full accent-[var(--primary)]"
          {...form.register("temperature", { valueAsNumber: true })}
        />
        <div className="flex justify-between text-xs text-muted-foreground">
          <span>{t("Tutarlı — doküman sorularında önerilen")}</span>
          <span>{t("Yaratıcı")}</span>
        </div>
        <Controller
          control={form.control}
          name="stream"
          render={({ field }) => (
            <ToggleCard
              checked={field.value}
              onChange={field.onChange}
              title={t("Cevabı yazıldıkça göster (akış)")}
              body={t(
                "Açıkken cevap kelime kelime gelir; kapalıysa tamamlanınca tek seferde. API'de stream: true isteyen uygulamalara da uygulanır."
              )}
            />
          )}
        />
      </div>
      <FormField
        id="wz-prompt"
        label={t("Talimat (sistem promptu)")}
        error={errors.system_prompt?.message}
        help={t("Kaynak gösterme ve uydurmama kurallarını silme; skill'ler bunun sonuna eklenir.")}
      >
        {(aria) => (
          <Textarea
            id="wz-prompt"
            rows={12}
            className="font-mono text-[13px]"
            {...aria}
            {...form.register("system_prompt")}
          />
        )}
      </FormField>
      {template && (
        <Button
          type="button"
          variant="link"
          size="sm"
          className="h-auto w-fit px-0"
          onClick={() => form.setValue("system_prompt", template.definition.system_prompt, { shouldDirty: true })}
        >
          {t("Şablondaki talimata dön")}
        </Button>
      )}
    </>
  )
}

function StepGuard({ guard }: { guard?: ReactNode }) {
  const { t } = useTranslation()
  return (
    <>
      <StepHead title={t("Koruma")} body={t("Kişisel verilerin modele ulaşmadan maskelenmesi (KVKK).")} />
      {guard ?? (
        <p className="text-sm text-muted-foreground">
          {t("Koruma kuralları kurum genelinde, Koruma kuralları ekranından yönetilir.")}
        </p>
      )}
    </>
  )
}

function StepTry({
  assistant,
  values,
  dirty,
  canManage,
  evaluation,
  openEvaluation,
}: {
  assistant?: Assistant
  values: WizardValues
  dirty: boolean
  canManage: boolean
  evaluation?: (draft: AssistantDraft | null) => ReactNode
  openEvaluation?: boolean
}) {
  const { t } = useTranslation()
  const draft: AssistantDraft = {
    definition: definitionOf(values, assistant?.definition),
    collection_ids: values.collection_ids,
  }
  if (!assistant) {
    return (
      <>
        <StepHead
          title={t("Dene ve yayınla")}
          body={t("Asistanı taslak olarak oluştur; sonra burada önizler ve yayınlarsın.")}
        />
        <p className="rounded-lg border border-dashed bg-card p-5 text-sm text-muted-foreground">
          {t(
            "Oluşturduktan sonra bu adımda pencere önizlemesi, değerlendirme, yayın, sürümler, API ile kullanım ve sitene gömme seçenekleri açılır. Yayınlanana kadar Sohbet'te ve API'de görünmez."
          )}
        </p>
      </>
    )
  }
  const manage = canManage && !!evaluation
  return (
    <>
      <StepHead
        title={t("Dene ve yayınla")}
        body={
          dirty
            ? t(
                "Kaydedilmemiş değişiklik var: önizleme kayıtlı taslakla, API yayındaki sürümle çalışır; değerlendirme formdaki ayarlarla."
              )
            : t("Taslağı önizle ve ölç, yayınla; API ve gömülü pencere yayındaki sürümü kullanır.")
        }
      />
      <Tabs defaultValue={openEvaluation && manage ? "degerlendir" : manage ? "onizleme" : "api"} className="gap-4">
        <TabsList className="flex-wrap">
          {manage && <TabsTrigger value="onizleme">{t("Önizleme")}</TabsTrigger>}
          {manage && <TabsTrigger value="degerlendir">{t("Değerlendir")}</TabsTrigger>}
          <TabsTrigger value="api">{t("API ile kullan")}</TabsTrigger>
          {manage && <TabsTrigger value="gom">{t("Sitene göm")}</TabsTrigger>}
          {manage && <TabsTrigger value="surumler">{t("Sürümler")}</TabsTrigger>}
        </TabsList>
        {manage && (
          <TabsContent value="onizleme">
            <EmbedPreview assistant={assistant} />
          </TabsContent>
        )}
        {manage && <TabsContent value="degerlendir">{evaluation!(dirty ? draft : null)}</TabsContent>}
        <TabsContent value="api">
          <div className="flex flex-col gap-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="text-[13px] text-muted-foreground">
                {t("OpenAI uyumlu API'de model adı olarak yaz; anahtar API anahtarları sayfasından.")}
              </p>
              {canManage ? (
                <Button asChild variant="outline" size="sm">
                  <Link to="/playground" search={{ mod: "asistan", asistan: assistant.id }}>
                    <FlaskConicalIcon aria-hidden /> {t("Playground'da aç")}
                  </Link>
                </Button>
              ) : (
                <Button asChild variant="outline" size="sm">
                  <Link to="/sohbet" search={{ ile: assistant.id }}>
                    <MessageSquareIcon aria-hidden /> {t("Sohbette aç")}
                  </Link>
                </Button>
              )}
            </div>
            <CodeBlock code={assistant.model_name} label="model" />
            <p className="text-[13px] text-muted-foreground">
              {assistant.published_version != null
                ? t(
                    "Bu ad yayındaki sürümü (v{{version}}) çalıştırır. Belirli bir sürüme sabitlemek için sonuna @v{{version}} ekle.",
                    {
                      version: assistant.published_version,
                    }
                  )
                : t("Asistan yayınlanana kadar bu ad API'de çalışmaz.")}
            </p>
            {assistant.test_version != null && assistant.test_version !== assistant.published_version && (
              <p className="text-[13px] text-muted-foreground">
                {t("Test ortamındaki sürümü (v{{version}}) denemek için: {{model}}@test", {
                  version: assistant.test_version,
                  model: assistant.model_name,
                })}
              </p>
            )}
            <CodeBlock
              label={t("Terminal")}
              code={`# Anahtarı bir kez değişkene ata ("$" işaretsiz, tırnak içinde)
export HISAR_API_KEY="sk-..."

curl ${PUBLIC_API_URL}/chat/completions \\
  -H "Authorization: Bearer $HISAR_API_KEY" \\
  -H "Content-Type: application/json" \\
  -d '{"model": "${assistant.model_name}", "messages": [{"role": "user", "content": "Merhaba"}]}'`}
            />
            <CodeBlock
              label={t("Çalıştırma API'si: onay ve dosya")}
              code={`# ${t("Bitene ya da onay gerekene kadar bekler (stream: true → olaylar, background: true → 202)")}
curl ${PUBLIC_API_URL}/runs \\
  -H "Authorization: Bearer $HISAR_API_KEY" \\
  -H "Content-Type: application/json" \\
  -d '{"model": "${assistant.model_name}", "input": "Merhaba"}'
# → {"id": "…", "status": "completed" | "requires_action", "output": {"text", "files"}, "required_action": …}

# ${t("Onay gerekiyorsa (API'de yazma: Onaylı): aynı anahtarla karar ver, çalıştırma kaldığı yerden sürer")}
curl ${PUBLIC_API_URL}/runs/<run_id>/actions/<action_id> \\
  -H "Authorization: Bearer $HISAR_API_KEY" -H "Content-Type: application/json" \\
  -d '{"decision": "approve"}'

# ${t("Üretilen dosya (kod çalıştırma): output.files[].id")}
curl -OJ ${PUBLIC_API_URL}/runs/<run_id>/files/<file_id> -H "Authorization: Bearer $HISAR_API_KEY"`}
            />
          </div>
        </TabsContent>
        {manage && (
          <TabsContent value="gom">
            <EmbedPanel assistant={assistant} />
          </TabsContent>
        )}
        {manage && (
          <TabsContent value="surumler">
            <VersionsPanel assistant={assistant} />
          </TabsContent>
        )}
      </Tabs>
    </>
  )
}

function Summary({
  values,
  templates,
  assistant,
}: {
  values: WizardValues
  templates: Template[]
  assistant?: Assistant
}) {
  const collections = useCollectionChoices()
  const skills = useSkills()
  const { t } = useTranslation()
  const template = templates.find((x) => x.slug === values.template_slug)
  const names = new Map((collections.data ?? []).map((c) => [c.id, c.name]))
  const skillNames = new Map((skills.data ?? []).map((s) => [s.slug, s.name]))
  return (
    <aside
      aria-label={t("Özet")}
      className="flex h-fit flex-col overflow-hidden rounded-xl border bg-card shadow-xs lg:sticky lg:top-20"
    >
      <div className="relative h-20">
        <AssistantArt seed={assistant?.id ?? (values.name || "yeni-asistan")} />
        <AssistantAvatar
          avatar={assistant?.avatar}
          seed={assistant?.slug ?? (values.name || "yeni")}
          name={values.name || t("Adsız asistan")}
          assistantId={assistant?.id}
          size="lg"
          className="absolute -bottom-6 left-5 rounded-full ring-4 ring-card"
        />
      </div>
      <div className="flex flex-col gap-4 p-5 pt-8 text-sm">
        <div>
          <p className="truncate text-base font-semibold">{values.name || t("Adsız asistan")}</p>
          <p className="text-[13px] text-muted-foreground">
            {template ? t("{{name}} şablonundan", { name: template.name }) : t("Şablon seçilmedi")}
          </p>
        </div>
        <SummaryRow
          label={t("Bilgi tabanı")}
          value={t("{{count}} koleksiyon", { count: values.collection_ids.length })}
        >
          {values.collection_ids
            .map((id) => names.get(id))
            .filter(Boolean)
            .join(", ")}
        </SummaryRow>
        <SummaryRow
          label={t("Model")}
          value={(() => {
            const m = MODELS.find((x) => x.value === values.model)
            return m ? t(m.label) : values.model
          })()}
        />
        <div className="flex flex-col gap-1.5">
          <span className="text-xs text-muted-foreground">{t("Yetenekler")}</span>
          <div className="flex flex-wrap gap-1">
            {values.tools.map((name) => {
              const label = TOOLS.find((x) => x.name === name)?.label
              return (
                <StatusBadge key={name} tone="neutral">
                  {label ? t(label) : name}
                </StatusBadge>
              )
            })}
            {values.skills.map((s) => (
              <span
                key={s}
                className="inline-flex h-5 items-center rounded-full border border-primary/30 bg-primary/10 px-2 text-xs text-primary"
              >
                {skillNames.get(s) ?? s}
              </span>
            ))}
            {values.mcp.map((m) => (
              <StatusBadge key={m} tone="success">
                {m}
              </StatusBadge>
            ))}
            {values.mcp.length > 0 && values.mcp_write && <StatusBadge tone="warning">{t("Onaylı yazma")}</StatusBadge>}
            {values.code_exec && <StatusBadge tone="neutral">{t("Kod çalıştırma")}</StatusBadge>}
            {values.code_exec && values.code_network && (
              <StatusBadge tone="neutral">{t("İnternete çıkabilir")}</StatusBadge>
            )}
            {values.delegates.length > 0 && (
              <StatusBadge tone="neutral">{t("{{count}} alt asistan", { count: values.delegates.length })}</StatusBadge>
            )}
            {!values.tools.length && !values.skills.length && !values.mcp.length && !values.code_exec && (
              <span className="text-xs text-muted-foreground">{t("Seçilmedi")}</span>
            )}
          </div>
        </div>
      </div>
    </aside>
  )
}

function SummaryRow({ label, value, children }: { label: string; value: string; children?: React.ReactNode }) {
  return (
    <div className="flex flex-col gap-0.5">
      <span className="text-xs text-muted-foreground">{label}</span>
      <span className="font-medium">{value}</span>
      {children && <span className="truncate text-xs text-muted-foreground">{children}</span>}
    </div>
  )
}

function StepHead({ title, body }: { title: string; body: string }) {
  return (
    <div className="flex flex-col gap-1">
      <h2 className="text-lg font-semibold">{title}</h2>
      <p className="text-sm text-muted-foreground">{body}</p>
    </div>
  )
}

function ToggleCard({
  checked,
  onChange,
  title,
  body,
  badges,
}: {
  checked: boolean
  onChange: (on: boolean) => void
  title: string
  body: string
  badges?: ReactNode
}) {
  return (
    <label
      className={cn(
        "flex cursor-pointer items-start gap-3 rounded-lg border p-3 transition-[border-color,background-color] duration-150 has-[:disabled]:cursor-not-allowed has-[:focus-visible]:ring-3 has-[:focus-visible]:ring-ring/50",
        checked ? "border-primary/50 bg-primary/5" : "hover:border-border-strong"
      )}
    >
      <input
        type="checkbox"
        className="mt-0.5 size-4 shrink-0 accent-[var(--primary)]"
        checked={checked}
        onChange={(e) => onChange(e.target.checked)}
      />
      <span className="flex flex-col gap-0.5">
        <span className="flex flex-wrap items-center gap-1.5 text-sm font-medium">
          {title}
          {badges}
        </span>
        <span className="text-xs text-muted-foreground">{body}</span>
      </span>
    </label>
  )
}
