/** Görüşme sonucu şemasının bir alanı (GS, ADR-100): ad, tür, açıklama ve türe göre kural (aralık, seçenekler, uzunluk,
 * gün aralığı, mesai, para birimi). Kurallar sunucuyla aynı (`schemas.ts` `outcomeForm`). */
import { useWatch } from "react-hook-form"
import { Trash2Icon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { FormField } from "@/components/shared/form-field"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { NativeSelect } from "@/components/ui/native-select"
import { Textarea } from "@/components/ui/textarea"
import type { Form } from "@/features/assistants/components/wizard/wizard-parts"
import { OUTCOME_CHOICE_LIMITS, type OutcomeFieldValues } from "@/features/assistants/schemas"
import { fieldTypeValues } from "@/lib/api-types.gen"
import { enumMap } from "@/lib/enum-map"
import { k } from "@/lib/i18n"

export const FIELD_TYPE_LABEL = enumMap(fieldTypeValues)<string>({
  integer: k("Tam sayı"),
  choice: k("Seçim"),
  boolean: k("Evet / hayır"),
  text: k("Metin"),
  date: k("Tarih"),
  datetime: k("Tarih ve saat"),
  money: k("Tutar"),
})

type RuleKey = Exclude<keyof OutcomeFieldValues, "key" | "type" | "description">

export function OutcomeFieldRow({ form, index, onRemove }: { form: Form; index: number; onRemove: () => void }) {
  const { t } = useTranslation()
  const type = useWatch({ control: form.control, name: `outcome.fields.${index}.type` })
  const errors = form.formState.errors.outcome?.fields?.[index]
  const id = (name: string) => `wz-outcome-${index}-${name}`
  const rule = (name: RuleKey, label: string, help?: string, placeholder?: string) => (
    <FormField id={id(name)} label={label} error={errors?.[name]?.message} help={help}>
      {(aria) => (
        <Input
          id={id(name)}
          inputMode={name === "currency" || name.startsWith("hours") ? "text" : "decimal"}
          placeholder={placeholder}
          {...aria}
          {...form.register(`outcome.fields.${index}.${name}`)}
        />
      )}
    </FormField>
  )
  return (
    <fieldset className="flex flex-col gap-3 rounded-md border p-3">
      <legend className="sr-only">{t("Alan {{n}}", { n: index + 1 })}</legend>
      <div className="grid gap-3 sm:grid-cols-[1fr_1fr_auto] sm:items-end">
        <FormField id={id("key")} label={t("Alan adı")} error={errors?.key?.message}>
          {(aria) => (
            <Input
              id={id("key")}
              placeholder="genel_puan"
              autoComplete="off"
              spellCheck={false}
              {...aria}
              {...form.register(`outcome.fields.${index}.key`)}
            />
          )}
        </FormField>
        <FormField id={id("type")} label={t("Tür")}>
          {(aria) => (
            <NativeSelect id={id("type")} {...aria} {...form.register(`outcome.fields.${index}.type`)}>
              {Object.entries(FIELD_TYPE_LABEL).map(([value, label]) => (
                <option key={value} value={value}>
                  {t(label)}
                </option>
              ))}
            </NativeSelect>
          )}
        </FormField>
        <Button
          type="button"
          variant="ghost"
          size="icon"
          aria-label={t("Alan {{n}}: kaldır", { n: index + 1 })}
          onClick={onRemove}
          className="justify-self-end"
        >
          <Trash2Icon aria-hidden />
        </Button>
      </div>
      <FormField
        id={id("description")}
        label={t("Açıklama")}
        error={errors?.description?.message}
        help={t("Model değeri bu açıklamaya göre görüşmeden çıkarır.")}
      >
        {(aria) => <Input id={id("description")} {...aria} {...form.register(`outcome.fields.${index}.description`)} />}
      </FormField>
      {(type === "integer" || type === "money") && (
        <div className="grid gap-3 sm:grid-cols-3">
          {rule("min", t("En az"))}
          {rule("max", t("En çok"))}
          {type === "money" && rule("currency", t("Para birimi"), undefined, "TRY")}
        </div>
      )}
      {type === "choice" && (
        <FormField
          id={id("choices")}
          label={t("Seçenekler")}
          error={errors?.choices?.message}
          help={t("Satır başına bir seçenek ({{min}}–{{max}}).", OUTCOME_CHOICE_LIMITS)}
        >
          {(aria) => (
            <Textarea id={id("choices")} rows={3} {...aria} {...form.register(`outcome.fields.${index}.choices`)} />
          )}
        </FormField>
      )}
      {type === "text" && (
        <div className="grid gap-3 sm:grid-cols-3">{rule("max_length", t("En çok karakter"), undefined, "500")}</div>
      )}
      {(type === "date" || type === "datetime") && (
        <div className="grid gap-3 sm:grid-cols-2">
          {rule("min_days", t("En erken (gün)"), t("Görüşme gününe göre; ör. 0 = aynı gün, -7 = bir hafta önce."))}
          {rule("max_days", t("En geç (gün)"), t("Görüşme gününe göre; ör. 30 = bir ay sonra."))}
        </div>
      )}
      {type === "datetime" && (
        <div className="grid gap-3 sm:grid-cols-2">
          {rule("hours_start", t("Mesai başlangıcı"), undefined, "09:00")}
          {rule("hours_end", t("Mesai bitişi"), undefined, "18:00")}
        </div>
      )}
    </fieldset>
  )
}
