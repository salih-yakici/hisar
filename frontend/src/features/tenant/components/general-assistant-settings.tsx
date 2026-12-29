import { MessageSquareIcon } from "lucide-react"
import { zodResolver } from "@hookform/resolvers/zod"
import { Controller, useForm, useWatch } from "react-hook-form"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { ErrorState } from "@/components/shared/error-state"
import { FormField } from "@/components/shared/form-field"
import { InlineError } from "@/components/shared/inline-error"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { Button } from "@/components/ui/button"
import { Switch } from "@/components/ui/switch"
import { Textarea } from "@/components/ui/textarea"
import { ApiError } from "@/lib/api-error"
import { applyServerError } from "@/lib/form-errors"
import { formatDateTime } from "@/lib/format"
import { k } from "@/lib/i18n"
import { hasPerm } from "@/lib/permissions"
import { cn } from "cn"
import {
  useGeneralAssistant,
  useGeneralAssistantCollections,
  useUpdateGeneralAssistant,
  useUpdateGeneralAssistantCollections,
} from "../hooks/use-tenant"
import {
  INSTRUCTIONS_MAX,
  generalAssistantSchema,
  generalCapabilities,
  toGeneralAssistantBody,
  type GeneralAssistantFormValues,
} from "../schemas"
import type { GeneralAssistant } from "../types"
import { GeneralCapabilitySwitches } from "./general-capability-switches"
import { GeneralCollections } from "./general-collections"
import { GeneralIdentityFields } from "./general-identity-fields"
import { GeneralReasoningField } from "./general-reasoning-field"
import { useGeneralReasoningSpec } from "@/lib/models/hooks"
import { REASONING_UNSUPPORTED } from "@/lib/models/reasoning"

const FIELDS = ["name", "avatar", "instructions", "collection_ids", "reasoning_effort", "voice"] as const
/** Sunucunun ayırt etmeyen ses reddi (GSS Kabul 3): hangi sebeple olduğu söylenmez. */
const VOICE_UNSUPPORTED = k("Bu ses genel sohbette kullanılamaz. Listeden başka bir ses seç.")
const VOICE_HIDDEN = k("Seçilen görüşme sesi genel sohbette kullanılamaz. Sesli görüşmeyi açıp başka bir ses seç.")
const SAME_SET = (a: readonly string[], b: readonly (string | undefined)[]) =>
  a.length === b.length && a.every((id) => b.includes(id))

/**
 * Yerleşik genel asistan (ADR-037, GY): Sohbet ekranındaki asistan. Kurum açar / kapatır, adını, simgesini ve
 * talimatını yazar (IKK), yetenekleri
 * tek tek açar (kod, dosya, belge, bellek, planlama, internet, grafik, sunum, sesli görüşme ve sesi); belge araması için
 * koleksiyon bağlar.
 * Talimat platformun temel talimatının ardına eklenir. `canEdit` (`studio.assistants.manage`) yoksa ayar salt okunur,
 * koleksiyonlar gizli; `perms`: sunum anahtarı bağlantısı (`docgen.templates.manage`) ve ses dinleme (`voice.use`, GSS)
 * yalnızca göstermek için; yetki backend'de.
 */
export function GeneralAssistantSettings({
  canEdit,
  webSearchInstalled = false,
  presentationsInstalled = false,
  perms = [],
}: {
  canEdit: boolean
  webSearchInstalled?: boolean
  presentationsInstalled?: boolean
  perms?: readonly string[]
}) {
  const settings = useGeneralAssistant()
  const links = useGeneralAssistantCollections(canEdit)
  if (settings.isPending || (canEdit && links.isPending)) return <LoadingSkeleton rows={4} />
  if (settings.isError) return <ErrorState error={settings.error} onRetry={() => void settings.refetch()} />
  if (canEdit && links.isError) return <ErrorState error={links.error} onRetry={() => void links.refetch()} />
  return (
    <GeneralAssistantForm
      data={settings.data}
      collectionIds={links.data?.collection_ids ?? []}
      canEdit={canEdit}
      webSearchInstalled={webSearchInstalled}
      presentationsInstalled={presentationsInstalled}
      canManagePresentations={hasPerm(perms, "docgen.templates.manage")}
      canListen={hasPerm(perms, "voice.use")}
    />
  )
}

function GeneralAssistantForm({
  data,
  collectionIds,
  canEdit,
  webSearchInstalled,
  presentationsInstalled,
  canManagePresentations,
  canListen,
}: {
  data: GeneralAssistant
  collectionIds: string[]
  canEdit: boolean
  webSearchInstalled: boolean
  presentationsInstalled: boolean
  canManagePresentations: boolean
  canListen: boolean
}) {
  const { t } = useTranslation()
  const save = useUpdateGeneralAssistant()
  const saveLinks = useUpdateGeneralAssistantCollections()
  const form = useForm<GeneralAssistantFormValues>({
    resolver: zodResolver(generalAssistantSchema),
    defaultValues: {
      enabled: data.enabled,
      name: data.name ?? "",
      avatar: data.avatar ?? null,
      instructions: data.instructions,
      ...generalCapabilities(data),
      reasoning_effort: data.reasoning_effort ?? "",
      voice: data.voice ?? null,
      collection_ids: collectionIds,
    },
  })
  const { errors, isDirty } = form.formState
  const enabled = useWatch({ control: form.control, name: "enabled" })
  const renamed = useWatch({ control: form.control, name: "name" }).trim() !== (data.name ?? "")
  const reasoning = useGeneralReasoningSpec()
  const pending = save.isPending || saveLinks.isPending
  const locked = !canEdit || pending

  // Önce koleksiyon bağı (404 / 409 alana düşer), sonra ayar; ikisi de olunca form kaydedilen değerle sıfırlanır
  const onSubmit = form.handleSubmit((values) => {
    const onError = (error: unknown) => {
      // Sesli görüşme kapalıyken seçici çizilmez: ses reddi görünür olsun diye formun altına (sessiz hata yok)
      if (!values.voice_call && error instanceof ApiError && error.details.some((d) => d.field === "voice"))
        return form.setError("root", { message: t(VOICE_HIDDEN) })
      applyServerError(
        form,
        error,
        { collection_not_found: "collection_ids", collection_archived: "collection_ids" },
        FIELDS,
        { reasoning_effort: REASONING_UNSUPPORTED, voice: VOICE_UNSUPPORTED }
      )
    }
    const saveSettings = () =>
      save.mutate(toGeneralAssistantBody(values, !!reasoning, data), {
        onSuccess: (saved) => {
          const reasoningEffort = saved.reasoning_effort ?? ""
          form.reset({
            ...values,
            enabled: saved.enabled,
            name: saved.name ?? "",
            avatar: saved.avatar ?? null,
            instructions: saved.instructions,
            reasoning_effort: reasoningEffort,
            voice: saved.voice ?? null,
          })
          toast.success(saved.enabled ? t("Genel asistan ayarı kaydedildi.") : t("Genel asistan kapatıldı."))
        },
        onError,
      })
    if (canEdit && !SAME_SET(values.collection_ids, form.formState.defaultValues?.collection_ids ?? [])) {
      saveLinks.mutate(values.collection_ids, { onSuccess: saveSettings, onError })
    } else saveSettings()
  })

  return (
    <form
      onSubmit={onSubmit}
      noValidate
      aria-labelledby="general-assistant-title"
      className={cn("flex flex-col gap-4 rounded-xl border p-5 shadow-xs", enabled ? "bg-card" : "bg-muted/40")}
    >
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center">
        <span className="flex size-11 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary">
          <MessageSquareIcon aria-hidden className="size-5" />
        </span>
        <div className="flex min-w-0 flex-1 flex-col gap-0.5">
          <h2 id="general-assistant-title" className="text-base font-semibold">
            {t("Genel asistan")} <span className="text-xs font-normal text-muted-foreground">{t("yerleşik")}</span>
          </h2>
          <p className="text-sm text-muted-foreground">
            {t(
              "Sohbet ekranında çalışanlarına yazma, özetleme ve genel sorularda yardım eder. Aşağıdaki yetenekleri kurum olarak tek tek açar ya da kapatırsın."
            )}
          </p>
          {data.changed_at && (
            <p className="text-xs text-muted-foreground">
              {t("Son değişiklik: {{date}}", { date: formatDateTime(data.changed_at) })}
            </p>
          )}
        </div>
        <Controller
          control={form.control}
          name="enabled"
          render={({ field }) => (
            <label className="flex items-center gap-3 text-sm font-medium">
              <Switch
                checked={field.value}
                onCheckedChange={field.onChange}
                disabled={locked}
                aria-label={t("Genel asistan")}
              />
              {field.value ? t("Açık") : t("Kapalı")}
            </label>
          )}
        />
      </div>

      {!canEdit && (
        <p className="text-label text-muted-foreground">
          {t("Bu ayarları yalnızca asistan yönetme izni olanlar değiştirebilir.")}
        </p>
      )}

      <GeneralIdentityFields form={form} disabled={locked || !enabled} />

      <FormField
        id="general-assistant-instructions"
        label={t("Talimat")}
        error={errors.instructions?.message}
        help={t("Asistanın kimliği, görevi ve üslubu burada yazar.")}
      >
        {(aria) => (
          <>
            {renamed && (
              <p
                id="general-assistant-renamed"
                className="rounded-lg border border-primary/25 bg-accent-soft px-3 py-2.5 text-label"
              >
                {t("Asistan adını talimattan öğrenir. Talimatta eski adı geçiyorsa orada da değiştir.")}
              </p>
            )}
            {/* Controller: devre dışı alanın değeri de formda kalır (register'da disabled alan undefined döner) */}
            <Controller
              control={form.control}
              name="instructions"
              render={({ field }) => (
                <Textarea
                  id="general-assistant-instructions"
                  rows={3}
                  maxLength={INSTRUCTIONS_MAX}
                  disabled={locked || !enabled}
                  placeholder={t("ör. Resmi bir dil kullan; müşteri adı ve fiyat bilgisi isteme.")}
                  {...aria}
                  aria-describedby={cn(aria["aria-describedby"], renamed && "general-assistant-renamed")}
                  name={field.name}
                  ref={field.ref}
                  value={field.value}
                  onChange={field.onChange}
                  onBlur={field.onBlur}
                />
              )}
            />
          </>
        )}
      </FormField>

      {reasoning && <GeneralReasoningField form={form} spec={reasoning} disabled={locked || !enabled} />}

      <GeneralCapabilitySwitches
        form={form}
        disabled={locked || !enabled}
        webSearchInstalled={webSearchInstalled}
        presentationsInstalled={presentationsInstalled}
        canManagePresentations={canManagePresentations}
        savedVoice={data.voice ?? null}
        voiceAvailable={data.voice_available}
        canListen={canListen}
      />

      {canEdit && <GeneralCollections form={form} disabled={locked || !enabled} />}

      {canEdit && (isDirty || errors.root) && (
        <div className="flex flex-wrap items-center justify-end gap-3">
          {errors.root && <InlineError className="min-w-0 flex-1 text-sm">{errors.root.message}</InlineError>}
          <Button type="button" variant="ghost" disabled={pending} onClick={() => form.reset()}>
            {t("Vazgeç")}
          </Button>
          <Button type="submit" disabled={pending || !isDirty}>
            {pending ? t("Kaydediliyor…") : t("Kaydet")}
          </Button>
        </div>
      )}
    </form>
  )
}
