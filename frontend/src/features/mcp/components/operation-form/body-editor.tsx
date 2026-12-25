/** Uç formunun gövdesi: örnek JSON ya da JSON Şeması yapıştırılır; düz gövde alan alan da yazılabilir. */
import { PlusIcon } from "lucide-react"
import { useFieldArray, type UseFormReturn, useWatch } from "react-hook-form"
import { useTranslation } from "react-i18next"

import { FormField } from "@/components/shared/form-field"
import { FilterChips } from "@/components/shared/browse/filter-chips"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Textarea } from "@/components/ui/textarea"
import { type BodyField, bodyFields, type FieldEdits, withFieldEdits } from "@/features/mcp/body-fields"
import { BODY_ISSUES, PARAM_TYPES, readBody, switchedBody } from "@/features/mcp/operation-draft"
import type { OperationFormValues } from "@/features/mcp/schemas"
import type { ApiOperation } from "@/features/mcp/types"
import { InputRow } from "./input-row"
import { fieldTypeText } from "@/features/mcp/operation-type-labels"

const TYPES = PARAM_TYPES.filter((x) => x !== "")

type Props = { form: UseFormReturn<OperationFormValues>; current: ApiOperation | null }

export function BodyEditor({ form, current }: Props) {
  const { t } = useTranslation()
  const v = useWatch({ control: form.control, compute: (values) => values })
  const switched = switchedBody(v, current)
  const hasBody = v.body_mode === "fields" ? v.body_fields.length > 0 : v.body_text.trim() !== ""
  return (
    <section className="flex flex-col gap-2">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-sm font-medium">{t("Gövde")}</h3>
        <FilterChips
          label={t("Gövdeyi nasıl gireceksin")}
          options={[
            { value: "json", label: t("JSON") },
            { value: "fields", label: t("Alan alan"), disabled: v.body_mode === "json" && !switched },
          ]}
          value={v.body_mode}
          onChange={(mode) => {
            if (mode === v.body_mode || !switched) return
            form.setValue("body_fields", switched.body_fields)
            form.setValue("body_text", switched.body_text)
            form.setValue("body_edits", switched.body_edits)
            form.setValue("body_mode", switched.body_mode, { shouldDirty: true })
            form.clearErrors(["body_text", "body_fields"])
          }}
        />
      </div>
      {v.body_mode === "fields" ? (
        <FieldRows form={form} />
      ) : (
        <JsonBody form={form} current={current} text={v.body_text} edits={v.body_edits} flat={switched !== null} />
      )}
      {hasBody && (
        <label className="flex min-h-8 items-center gap-2 self-start text-sm">
          <input type="checkbox" className="size-4 accent-[var(--primary)]" {...form.register("body_required")} />
          {t("Gövdesiz çağrılamaz")}
        </label>
      )}
    </section>
  )
}

function JsonBody({ form, current, text, edits, flat }: Props & { text: string; edits: FieldEdits; flat: boolean }) {
  const { t } = useTranslation()
  const body = readBody(text, current)
  const schema = body.kind === "example" || body.kind === "schema" ? withFieldEdits(body.schema, edits) : null
  const fields = schema ? bodyFields(schema) : []
  const edit = (pointer: string, change: FieldEdits[string]) =>
    form.setValue("body_edits", { ...edits, [pointer]: { ...edits[pointer], ...change } }, { shouldDirty: true })
  return (
    <>
      <FormField
        id="operation-body"
        label={t("Örnek gövde ya da JSON Şeması")}
        error={body.kind === "issue" ? BODY_ISSUES[body.issue] : undefined}
        help={t("API'ye gönderilen örnek bir gövde yapıştır. Nesne, liste ve iç içe alanlar desteklenir.")}
      >
        {(aria) => (
          <Textarea
            id="operation-body"
            rows={8}
            spellCheck={false}
            autoComplete="off"
            className="max-h-72 font-mono text-xs"
            translate="no"
            placeholder={'{ "konu": "…", "etiketler": ["…"] }'}
            {...aria}
            {...form.register("body_text")}
          />
        )}
      </FormField>
      {body.kind !== "issue" && (
        <p className="text-label text-muted-foreground">
          {body.kind === "empty"
            ? t("Boş bırakırsan istek gövdesiz gönderilir.")
            : fields.length === 0
              ? t("Alan bulunamadı; gövde serbest JSON olarak gönderilir.")
              : body.kind === "schema"
                ? t("JSON Şeması tanındı. Zorunlu olmayanların işaretini kaldır.")
                : t(
                    "Alanlar örnekten çıkarıldı, örnekteki değerler gönderilmez. Zorunlu olmayanların işaretini kaldır."
                  )}
          {schema?.type === "array" && ` ${t("Gövde bir liste; alanlar her öğe için geçerli.")}`}
          {fields.length > 0 && !flat && ` ${t("Bu gövde alan alan gösterilemez.")}`}
        </p>
      )}
      {fields.length > 0 && (
        <ul className="flex flex-col divide-y" aria-label={t("Gövde alanları")}>
          {fields.map((f) => (
            <JsonField
              key={f.pointer}
              field={f}
              text={edits[f.pointer]?.description ?? f.description}
              onEdit={(change) => edit(f.pointer, change)}
            />
          ))}
        </ul>
      )}
    </>
  )
}

/** Örnekten ya da şemadan okunan alan: adı ve türü metinden, zorunluluğu ve açıklaması buradan. `text`: yazılan
 * açıklama (şemaya kırpılmış girer). */
function JsonField({
  field: f,
  text,
  onEdit,
}: {
  field: BodyField
  text: string
  onEdit: (change: FieldEdits[string]) => void
}) {
  const { t } = useTranslation()
  return (
    <li className="flex flex-wrap items-center gap-2 py-2">
      <span className="flex min-w-40 flex-1 flex-col" style={{ paddingLeft: `${f.depth}rem` }}>
        <span className="font-mono text-label break-all" translate="no">
          {f.name}
        </span>
        <span className="text-xs break-words text-muted-foreground">{fieldTypeText(f)}</span>
      </span>
      <label className="flex min-h-8 items-center gap-2 text-sm">
        <input
          type="checkbox"
          className="size-4 accent-[var(--primary)]"
          aria-label={t("{{field}} zorunlu", { field: f.path })}
          checked={f.required}
          onChange={(e) => onEdit({ required: e.target.checked })}
        />
        {t("Zorunlu")}
      </label>
      <Input
        aria-label={t("{{field}} açıklaması", { field: f.path })}
        placeholder={t("Ne yazılmalı?")}
        maxLength={300}
        className="min-w-48 flex-2"
        value={text}
        onChange={(e) => onEdit({ description: e.target.value })}
      />
    </li>
  )
}

function FieldRows({ form }: { form: UseFormReturn<OperationFormValues> }) {
  const { t } = useTranslation()
  const rows = useFieldArray({ control: form.control, name: "body_fields" })
  return (
    <>
      <p className="text-label text-muted-foreground">{t("İç içe yapı için JSON kullan.")}</p>
      {rows.fields.length > 0 && (
        <ul className="flex flex-col divide-y" aria-label={t("Gövde alanları")}>
          {rows.fields.map((row, i) => (
            <InputRow
              key={row.id}
              form={form}
              list="body_fields"
              index={i}
              label={t("{{n}}. alan", { n: i + 1 })}
              types={TYPES}
              onRemove={() => rows.remove(i)}
            />
          ))}
        </ul>
      )}
      <Button
        type="button"
        size="sm"
        variant="ghost"
        className="self-start"
        onClick={() =>
          rows.append(
            { name: "", type: "string", required: true, description: "" },
            { focusName: `body_fields.${rows.fields.length}.name` }
          )
        }
      >
        <PlusIcon aria-hidden /> {t("Gövde alanı ekle")}
      </Button>
    </>
  )
}
