/** Profil düzenleyici (KS): ad, kip, kurallar (taban kilitli), engel metinleri (mesaj ve cevap, KYR K1); yan sütunda
 * taslakla Dene. Kayıtta "uygulanacak" özeti; yeni profil izle kipinde başlar. */
import { useMemo, useState } from "react"
import { Controller, useForm, useWatch } from "react-hook-form"
import { zodResolver } from "@hookform/resolvers/zod"
import { ArrowLeftIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { FormField } from "@/components/shared/form-field"
import { InlineError } from "@/components/shared/inline-error"
import { UnsavedGuard } from "@/components/shared/unsaved-guard"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Textarea } from "@/components/ui/textarea"
import { applyServerError } from "@/lib/form-errors"
import { k } from "@/lib/i18n"
import { useTenantLimits } from "@/lib/tenant-limits/hooks"
import { useCreateProfile, useUpdateProfile } from "../hooks/use-guard"
import { newRules } from "../rules"
import { NAME_MAX, REFUSAL_MAX, profileSchemaFor, type ProfileValues } from "../schemas"
import type { GuardPolicy, GuardProfile, GuardRules, GuardStatus } from "../types"
import { AppliedNote } from "./applied-note"
import { ModePicker } from "./mode-picker"
import { RulesEditor } from "./rules-editor/rules-editor"
import { TryPanel } from "./try-panel"

const REFUSAL_PLACEHOLDER = k("Örn. Bu konuda yardımcı olamıyorum. Sorularınız için BT destek hattını arayabilirsiniz.")
const FIELDS = ["name", "mode", "refusal", "refusal_output", "rules"] as const

const valuesOf = (p: GuardProfile | undefined, status: GuardStatus): ProfileValues => ({
  name: p?.name ?? "",
  mode: p?.policy.mode ?? "monitor",
  refusal: p?.policy.refusal ?? "",
  refusal_output: p?.policy.refusal_output ?? "",
  rules: p?.policy.rules ?? newRules(status.entities),
})

const policyOf = (v: ProfileValues): GuardPolicy => ({
  mode: v.mode,
  refusal: v.refusal.trim() || null,
  refusal_output: v.refusal_output.trim() || null,
  rules: v.rules,
})

export function ProfileEditor({
  profile,
  profiles,
  floor,
  status,
  canManage,
  onDone,
}: {
  /** Düzenlenen profil; yoksa yeni profil */
  profile?: GuardProfile
  profiles: GuardProfile[]
  floor: GuardRules
  status: GuardStatus
  canManage: boolean
  onDone: () => void
}) {
  const { t } = useTranslation()
  const limits = useTenantLimits()
  const resolver = useMemo(() => zodResolver(profileSchemaFor(limits)), [limits])
  const form = useForm<ProfileValues>({ resolver, defaultValues: valuesOf(profile, status) })
  const create = useCreateProfile()
  // Düzenleyici başına bir anahtar; hatadan sonra gövde değişebileceği için yenilenir (idempotency_key_reused olmasın)
  const [idempotencyKey, setIdempotencyKey] = useState(() => crypto.randomUUID())
  const update = useUpdateProfile()
  const pending = create.isPending || update.isPending
  const { errors, isDirty } = form.formState
  const [mode, refusal, refusalOutput, rules] = useWatch({
    control: form.control,
    name: ["mode", "refusal", "refusal_output", "rules"],
  })
  const draft = policyOf({ name: "", mode, refusal, refusal_output: refusalOutput, rules })

  const onSubmit = form.handleSubmit((v) => {
    const body = { name: v.name, policy: policyOf(v) }
    const onError = (error: unknown) => {
      setIdempotencyKey(crypto.randomUUID())
      applyServerError(
        form,
        error,
        {
          guard_profile_name_taken: "name",
          guard_profile_limit_reached: "name",
          guard_topic_limit_reached: "rules.topics",
        },
        FIELDS
      )
    }
    const onSuccess = (p: GuardProfile) => {
      toast.success(t("“{{name}}” kaydedildi.", { name: p.name }))
      form.reset(valuesOf(p, status))
      onDone()
    }
    if (profile) update.mutate({ id: profile.id, body }, { onSuccess, onError })
    else create.mutate({ body, idempotencyKey }, { onSuccess, onError })
  })

  return (
    <div className="grid grid-cols-[minmax(0,1fr)] gap-6 xl:grid-cols-[minmax(0,1fr)_400px]">
      <UnsavedGuard dirty={isDirty && !pending} />
      <form onSubmit={(e) => void onSubmit(e)} noValidate className="flex min-w-0 flex-col gap-8">
        <div className="flex flex-col gap-3">
          <Button type="button" variant="ghost" size="sm" className="self-start" onClick={onDone}>
            <ArrowLeftIcon aria-hidden /> {t("Profiller")}
          </Button>
          <h2 className="text-xl font-semibold">
            {profile ? t("“{{name}}” profilini düzenle", { name: profile.name }) : t("Yeni profil")}
          </h2>
          {!canManage && (
            <p className="text-sm text-muted-foreground">{t("Profilleri kurum yöneticisi değiştirir.")}</p>
          )}
        </div>
        <fieldset disabled={!canManage} className="flex min-w-0 flex-col gap-8">
          <legend className="sr-only">{t("Profil")}</legend>
          <FormField id="profile-name" label={t("Ad")} error={errors.name?.message}>
            {(aria) => <Input id="profile-name" {...aria} maxLength={NAME_MAX} {...form.register("name")} />}
          </FormField>
          <Controller
            control={form.control}
            name="mode"
            render={({ field }) => <ModePicker value={field.value} onChange={field.onChange} />}
          />
          <Controller
            control={form.control}
            name="rules"
            render={({ field }) => (
              <RulesEditor
                value={field.value}
                onChange={field.onChange}
                status={status}
                floor={floor}
                canManage={canManage}
                errors={{ custom: errors.rules?.custom?.message, topics: errors.rules?.topics?.message }}
              />
            )}
          />
          <section aria-labelledby="profile-refusals" className="flex flex-col gap-4">
            <h3 id="profile-refusals" className="text-base font-semibold">
              {t("Engel metinleri")}
            </h3>
            <FormField
              id="profile-refusal"
              label={t("Mesaj engellendiğinde gösterilecek metin")}
              error={errors.refusal?.message}
              help={t(
                "Kullanıcının mesajı engellendiğinde sohbette, gömülü pencerede, sesli asistanda ve dış API'de bu metin gösterilir. Boş bırakırsan genel engel iletisi gösterilir."
              )}
            >
              {(aria) => (
                <Textarea
                  id="profile-refusal"
                  {...aria}
                  rows={2}
                  maxLength={REFUSAL_MAX}
                  placeholder={t(REFUSAL_PLACEHOLDER)}
                  {...form.register("refusal")}
                />
              )}
            </FormField>
            <FormField
              id="profile-refusal-output"
              label={t("Cevap engellendiğinde gösterilecek metin")}
              error={errors.refusal_output?.message}
              help={t(
                "Asistanın cevabı engellendiğinde bu metin gösterilir. Boş bırakırsan mesaj metni kullanılır; o da boşsa genel engel iletisi."
              )}
            >
              {(aria) => (
                <Textarea
                  id="profile-refusal-output"
                  {...aria}
                  rows={2}
                  maxLength={REFUSAL_MAX}
                  placeholder={t(REFUSAL_PLACEHOLDER)}
                  {...form.register("refusal_output")}
                />
              )}
            </FormField>
          </section>
        </fieldset>
        {canManage && (
          <div
            role="region"
            aria-label={t("Kaydet")}
            className="sticky bottom-4 z-10 flex flex-wrap items-center gap-3 rounded-xl border bg-card/95 p-4 shadow-lg backdrop-blur-md"
          >
            <div className="min-w-0 flex-1 basis-64" aria-live="polite">
              <AppliedNote policy={draft} floor={floor} />
              <InlineError>{errors.root?.message}</InlineError>
            </div>
            <Button type="button" variant="ghost" disabled={pending} onClick={onDone}>
              {t("Vazgeç")}
            </Button>
            <Button type="submit" disabled={pending || (!isDirty && !!profile)}>
              {pending ? t("Kaydediliyor…") : t("Kaydet")}
            </Button>
          </div>
        )}
      </form>
      {canManage && (
        <TryPanel
          profiles={profiles}
          status={status}
          topics={[...(floor.topics ?? []), ...(draft.rules?.topics ?? [])]}
          draft={draft}
          compact
        />
      )}
    </div>
  )
}
