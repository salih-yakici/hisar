import { useState } from "react"
import { Controller, useForm, useWatch } from "react-hook-form"
import { zodResolver } from "@hookform/resolvers/zod"
import { Link, useNavigate } from "@tanstack/react-router"
import { ArrowLeftIcon } from "lucide-react"
import { toast } from "sonner"

import { ChatConversation } from "@/components/shared/chat-conversation"
import { CodeBlock } from "@/components/shared/code-block"
import { FormField } from "@/components/shared/form-field"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { PageHeader } from "@/components/shared/page-header"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select"
import { Textarea } from "@/components/ui/textarea"
import { PUBLIC_API_URL } from "@/lib/config"
import { applyServerError } from "@/lib/form-errors"
import { useAssistantChat, useCatalog, useCollectionChoices, useUpdateAssistant } from "../hooks/use-assistants"
import { editorSchema, type EditorInput, type EditorValues } from "../schemas"
import { MODELS, TOOLS } from "../tools"
import type { Assistant, AssistantDraft } from "../types"
import { AssistantBadge } from "./assistant-badge"
import { CollectionPicker } from "./collection-picker"
import { DeleteAssistantButton } from "./delete-assistant-dialog"

const FIELDS = ["name", "description", "model", "system_prompt", "tools", "collection_ids"] as const

/**
 * Düzenleme ekranı — form, akış tasarımcısı değil (docs/10, ADR-006). Sağda canlı test: owner/admin
 * kaydetmeden, formdaki taslakla dener. Üye yalnızca kayıtlı asistanla sohbet eder.
 */
export function AssistantEditor({ assistant, canManage }: { assistant: Assistant; canManage: boolean }) {
  const update = useUpdateAssistant()
  const chat = useAssistantChat()
  const collections = useCollectionChoices()
  const catalog = useCatalog()
  const navigate = useNavigate()
  const [showPrompt, setShowPrompt] = useState(false)
  const defaults: EditorInput = {
    name: assistant.name,
    description: assistant.description ?? "",
    model: assistant.definition.model,
    system_prompt: assistant.definition.system_prompt,
    tools: assistant.definition.tools,
    collection_ids: assistant.collection_ids,
  }
  const form = useForm<EditorInput, unknown, EditorValues>({
    resolver: zodResolver(editorSchema),
    defaultValues: defaults,
    mode: "onSubmit",
    reValidateMode: "onChange",
  })
  const { errors, isDirty } = form.formState
  const watched = useWatch({ control: form.control }) as EditorInput

  const definitionOf = (v: EditorInput) => ({
    ...assistant.definition,
    model: v.model,
    system_prompt: v.system_prompt.trim(),
    tools: v.tools,
  })

  const onSubmit = form.handleSubmit(async (values) => {
    if (update.isPending) return
    try {
      const saved = await update.mutateAsync({
        id: assistant.id,
        body: {
          name: values.name,
          description: values.description,
          definition: definitionOf({ ...values, description: values.description ?? "" }),
          collection_ids: values.collection_ids,
        },
      })
      toast.success(`“${saved.name}” kaydedildi.`)
      form.reset({ ...defaults, ...values, description: values.description ?? "" })
    } catch (error) {
      applyServerError(form, error, { tool_limit_reached: "tools", collection_not_found: "collection_ids" }, FIELDS)
    }
  })

  const draft: AssistantDraft | undefined =
    canManage && isDirty
      ? { definition: definitionOf(watched), collection_ids: watched.collection_ids ?? [] }
      : undefined
  const template = catalog.data?.find((t) => t.slug === assistant.template_slug)

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-col gap-2">
        <Link
          to="/asistanlar"
          className="inline-flex w-fit items-center gap-1 text-[13px] text-muted-foreground underline-offset-4 hover:underline"
        >
          <ArrowLeftIcon aria-hidden className="size-3.5" /> Asistanlar
        </Link>
        <PageHeader
          title={assistant.name}
          description={assistant.template_name ? `${assistant.template_name} şablonundan` : undefined}
          actions={
            canManage ? (
              <DeleteAssistantButton assistant={assistant} onDeleted={() => navigate({ to: "/asistanlar" })} />
            ) : undefined
          }
        />
        <div>
          <AssistantBadge verified={assistant.verified} />
        </div>
      </div>

      <div className="grid grid-cols-[minmax(0,1fr)] gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)] lg:items-start">
        <form
          onSubmit={onSubmit}
          noValidate
          className="flex flex-col gap-5 rounded-lg border bg-card p-5"
          aria-label="Asistan ayarları"
        >
          <fieldset disabled={!canManage || update.isPending} className="flex flex-col gap-5">
            <FormField id="as-name" label="Ad" error={errors.name?.message}>
              {(aria) => <Input id="as-name" autoComplete="off" {...aria} {...form.register("name")} />}
            </FormField>
            <FormField id="as-desc" label="Açıklama (isteğe bağlı)" error={errors.description?.message}>
              {(aria) => <Textarea id="as-desc" rows={2} {...aria} {...form.register("description")} />}
            </FormField>
            <FormField
              id="as-model"
              label="Model"
              error={errors.model?.message}
              help={MODELS.find((m) => m.value === watched.model)?.help}
            >
              {(aria) => (
                <NativeSelect id="as-model" {...aria} {...form.register("model")}>
                  {MODELS.map((m) => (
                    <NativeSelectOption key={m.value} value={m.value}>
                      {m.label}
                    </NativeSelectOption>
                  ))}
                </NativeSelect>
              )}
            </FormField>
            <div className="flex flex-col gap-1.5">
              <span className="text-sm leading-none font-medium">Bilgi tabanı (koleksiyonlar)</span>
              <p className="text-xs text-muted-foreground">
                Her zaman değiştirilebilir. API'den gelen istek bağlı koleksiyonların hepsinde arar; portalda her
                kullanıcı yalnızca kendi gruplarının gördüğünde.
              </p>
              {collections.isPending ? (
                <LoadingSkeleton rows={2} />
              ) : (
                <Controller
                  control={form.control}
                  name="collection_ids"
                  render={({ field }) => (
                    <CollectionPicker
                      collections={collections.data ?? []}
                      value={field.value}
                      onChange={(v) => field.onChange(v)}
                      disabled={!canManage}
                    />
                  )}
                />
              )}
              {errors.collection_ids?.message && (
                <p className="text-xs text-destructive">{errors.collection_ids.message}</p>
              )}
            </div>
            <fieldset className="flex flex-col gap-1.5">
              <legend className="mb-1.5 text-sm leading-none font-medium">Araçlar</legend>
              <Controller
                control={form.control}
                name="tools"
                render={({ field }) => (
                  <ul className="flex flex-col divide-y rounded-md border">
                    {TOOLS.map((t) => (
                      <li key={t.name}>
                        <label className="flex min-h-11 cursor-pointer items-start gap-3 px-3 py-2 has-[:disabled]:cursor-not-allowed">
                          <input
                            type="checkbox"
                            className="mt-0.5 size-4 shrink-0 accent-[var(--primary)]"
                            checked={field.value.includes(t.name)}
                            onChange={(e) =>
                              field.onChange(
                                e.target.checked ? [...field.value, t.name] : field.value.filter((v) => v !== t.name)
                              )
                            }
                          />
                          <span className="flex flex-col">
                            <span className="text-sm">{t.label}</span>
                            <span className="text-xs text-muted-foreground">{t.help}</span>
                          </span>
                        </label>
                      </li>
                    ))}
                  </ul>
                )}
              />
              {errors.tools?.message && <p className="text-xs text-destructive">{errors.tools.message}</p>}
            </fieldset>
            <div className="flex flex-col gap-2">
              <Button
                type="button"
                variant="ghost"
                size="sm"
                className="w-fit px-0"
                aria-expanded={showPrompt || !!errors.system_prompt}
                aria-controls="as-prompt-alan"
                onClick={() => setShowPrompt((v) => !v)}
              >
                {showPrompt || errors.system_prompt ? "Talimatı gizle" : "Talimatı düzenle"}
              </Button>
              <div id="as-prompt-alan" hidden={!(showPrompt || errors.system_prompt)}>
                <FormField
                  id="as-prompt"
                  label="Talimat (sistem promptu)"
                  error={errors.system_prompt?.message}
                  help="Asistanın nasıl davranacağını anlatır. Kaynak gösterme ve uydurmama kurallarını silme."
                >
                  {(aria) => (
                    <Textarea
                      id="as-prompt"
                      rows={12}
                      className="font-mono text-[13px]"
                      {...aria}
                      {...form.register("system_prompt")}
                    />
                  )}
                </FormField>
                {template && canManage && (
                  <Button
                    type="button"
                    variant="link"
                    size="sm"
                    className="h-auto px-0 text-[13px]"
                    onClick={() =>
                      form.setValue("system_prompt", template.definition.system_prompt, { shouldDirty: true })
                    }
                  >
                    Şablondaki talimata dön
                  </Button>
                )}
              </div>
            </div>
          </fieldset>
          {errors.root && (
            <p role="alert" className="text-sm text-destructive">
              {errors.root.message}
            </p>
          )}
          {canManage && (
            <div className="flex flex-wrap items-center gap-3">
              <Button type="submit" disabled={update.isPending || !isDirty}>
                {update.isPending ? "Kaydediliyor…" : "Kaydet"}
              </Button>
              {isDirty && (
                <Button type="button" variant="ghost" onClick={() => form.reset(defaults)} disabled={update.isPending}>
                  Değişiklikleri geri al
                </Button>
              )}
              <span className="text-[13px] text-muted-foreground" aria-live="polite">
                {isDirty
                  ? "Kaydedilmemiş değişiklik var — sağda bu haliyle deneyebilirsin."
                  : "Tüm değişiklikler kayıtlı."}
              </span>
            </div>
          )}
        </form>

        <div className="flex min-w-0 flex-col gap-4 lg:sticky lg:top-4">
          <section aria-labelledby="dene-baslik" className="flex min-w-0 flex-col gap-3 rounded-lg border bg-card p-5">
            <div className="flex flex-col gap-1">
              <h2 id="dene-baslik" className="text-[15px] font-medium">
                Dene
              </h2>
              <p className="text-[13px] text-muted-foreground">
                {draft ? "Kaydedilmemiş ayarlarla deniyorsun." : "Kayıtlı ayarlarla deniyorsun."}
              </p>
            </div>
            <ChatConversation
              key={assistant.id}
              label="Asistanı dene"
              send={(messages) => chat.mutateAsync({ id: assistant.id, messages, draft })}
              intro="Bir soru sor; asistan bağlı koleksiyonlarda arayıp kaynak numaralarıyla cevap verir."
              examples={template?.example_questions ?? []}
            />
          </section>
          <section aria-labelledby="api-baslik" className="flex min-w-0 flex-col gap-3 rounded-lg border bg-card p-5">
            <h2 id="api-baslik" className="text-[15px] font-medium">
              Uygulamandan kullan
            </h2>
            <p className="text-[13px] text-muted-foreground">
              OpenAI uyumlu API'de model adı olarak yaz; anahtar API anahtarları sayfasından.
            </p>
            <CodeBlock code={assistant.model_name} label="model" />
            <CodeBlock
              label="Terminal"
              code={`curl ${PUBLIC_API_URL}/chat/completions \\
  -H "Authorization: Bearer $HISAR_API_KEY" \\
  -H "Content-Type: application/json" \\
  -d '{"model": "${assistant.model_name}", "messages": [{"role": "user", "content": "Merhaba"}]}'`}
            />
          </section>
        </div>
      </div>
    </div>
  )
}
