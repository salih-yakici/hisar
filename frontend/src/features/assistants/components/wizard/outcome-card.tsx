/** Görüşme sonucu kartı (GS, ADR-100; K13): ses kanalı açıkken asistanın görüşmeden kaydedeceği alanlar. Varsayılan
 * kapalı; açıkken görüşme sonrası analiz alanları dökümden çıkarır, sunucu doğrular. Kayıt koşulu tutmazsa sonuç
 * yazılmaz. Kurumda görüşme analizi kapalıysa uyarı (K3). Sunucunun doğrulama hatası sihirbazın form altında (K16). */
import { Controller, useFieldArray, useWatch } from "react-hook-form"
import { ClipboardListIcon, PlusIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { FormField } from "@/components/shared/form-field"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { NativeSelect } from "@/components/ui/native-select"
import { Switch } from "@/components/ui/switch"
import { OutcomeFieldRow } from "@/features/assistants/components/wizard/outcome-field-row"
import type { Form } from "@/features/assistants/components/wizard/wizard-parts"
import { OUTCOME_FIELDS_MAX, OUTCOME_WHEN_TYPES, outcomeChoices } from "@/features/assistants/schemas"
import { OUTCOME_FIELD_NEW } from "@/features/assistants/wizard-values"
import { useTenantLimits } from "@/lib/tenant-limits/hooks"

export function OutcomeCard({ form }: { form: Form }) {
  const { t } = useTranslation()
  const limits = useTenantLimits()
  const enabled = useWatch({ control: form.control, name: "outcome.enabled" })
  const fields = useWatch({ control: form.control, name: "outcome.fields" })
  const whenField = useWatch({ control: form.control, name: "outcome.when_field" })
  const rows = useFieldArray({ control: form.control, name: "outcome.fields" })
  const errors = form.formState.errors.outcome
  const target = fields.find((f) => f.key.trim() !== "" && f.key.trim() === whenField)
  const whenOptions = fields.filter((f) => f.key.trim() !== "" && OUTCOME_WHEN_TYPES.includes(f.type))
  return (
    <div className="flex flex-col gap-3 rounded-lg border p-4">
      <Controller
        control={form.control}
        name="outcome.enabled"
        render={({ field }) => (
          <div className="flex items-start justify-between gap-4">
            <div className="flex min-w-0 items-start gap-3">
              <span className="flex size-9 shrink-0 items-center justify-center rounded-lg bg-voice/10 text-voice">
                <ClipboardListIcon aria-hidden className="size-4" />
              </span>
              <div className="flex min-w-0 flex-col gap-1">
                <label htmlFor="wz-outcome" className="text-sm font-medium">
                  {t("Görüşme sonucunu kaydet")}
                </label>
                <p id="wz-outcome-description" className="text-label break-words text-muted-foreground">
                  {t(
                    "Görüşmeden sonra seçtiğin alanlar dökümden çıkarılır, doğrulanır ve kaydedilir; kurumun sistemi webhook ve API ile alır. Her görüşme kaydedilmez: kayıt koşulu tutanlar."
                  )}
                </p>
              </div>
            </div>
            <Switch
              id="wz-outcome"
              aria-describedby="wz-outcome-description"
              checked={field.value}
              onCheckedChange={field.onChange}
            />
          </div>
        )}
      />
      {(enabled || fields.length > 0) && ( // kapalı ama alanlı şema korunur; hatası görünür kalsın
        <div className="flex flex-col gap-3 border-t pt-3">
          {!enabled && (
            <p className="text-label text-muted-foreground">
              {t("Kapalı: alanlar saklanır ama görüşmelerde sonuç kaydedilmez.")}
            </p>
          )}
          {limits.voice_call_analysis === 0 && (
            <p role="status" className="rounded-lg border border-warning/40 bg-warning/5 p-3 text-sm">
              {t("Kurumda görüşme analizi kapalı; sonuç kaydedilmez. Açılması için yöneticine başvur.")}
            </p>
          )}
          <FormField
            id="wz-outcome-name"
            label={t("Şema adı")}
            error={errors?.name?.message}
            help={t("Küçük harf, rakam ve tire; ör. memnuniyet-anketi.")}
          >
            {(aria) => (
              <Input
                id="wz-outcome-name"
                autoComplete="off"
                spellCheck={false}
                {...aria}
                {...form.register("outcome.name")}
              />
            )}
          </FormField>
          {rows.fields.map((row, i) => (
            <OutcomeFieldRow key={row.id} form={form} index={i} onRemove={() => rows.remove(i)} />
          ))}
          {errors?.fields?.root?.message || errors?.fields?.message ? (
            <p className="text-label text-destructive">
              {t(errors.fields.root?.message ?? errors.fields.message ?? "")}
            </p>
          ) : null}
          <Button
            type="button"
            variant="outline"
            className="self-start"
            disabled={rows.fields.length >= OUTCOME_FIELDS_MAX}
            onClick={() => rows.append({ ...OUTCOME_FIELD_NEW })}
          >
            <PlusIcon aria-hidden />
            {t("Alan ekle")}
          </Button>
          <div className="grid gap-3 sm:grid-cols-2">
            <FormField
              id="wz-outcome-when"
              label={t("Kayıt koşulu")}
              error={errors?.when_field?.message}
              help={t("Yalnızca bu alan seçilen değeri alınca kaydet (ör. ankete katılmayı kabul etti).")}
            >
              {(aria) => (
                <NativeSelect id="wz-outcome-when" {...aria} {...form.register("outcome.when_field")}>
                  <option value="">{t("Her görüşmede kaydet")}</option>
                  {whenOptions.map((f) => (
                    <option key={f.key} value={f.key.trim()}>
                      {f.key.trim()}
                    </option>
                  ))}
                </NativeSelect>
              )}
            </FormField>
            {target && (
              <FormField id="wz-outcome-equals" label={t("Değeri")} error={errors?.when_equals?.message}>
                {(aria) =>
                  target.type === "integer" ? (
                    <Input
                      id="wz-outcome-equals"
                      inputMode="numeric"
                      {...aria}
                      {...form.register("outcome.when_equals")}
                    />
                  ) : (
                    <NativeSelect id="wz-outcome-equals" {...aria} {...form.register("outcome.when_equals")}>
                      <option value="">{t("Seç")}</option>
                      {target.type === "boolean" ? (
                        <>
                          <option value="true">{t("Evet")}</option>
                          <option value="false">{t("Hayır")}</option>
                        </>
                      ) : (
                        outcomeChoices(target.choices).map((v) => (
                          <option key={v} value={v}>
                            {v}
                          </option>
                        ))
                      )}
                    </NativeSelect>
                  )
                }
              </FormField>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
