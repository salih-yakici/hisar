/** Uç formunda tek girdi satırı: parametre ya da elle eklenen gövde alanı. */
import { XIcon } from "lucide-react"
import { type UseFormReturn, useWatch } from "react-hook-form"
import { useTranslation } from "react-i18next"

import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select"
import type { ParamType } from "@/features/mcp/operation-draft"
import type { OperationFormValues } from "@/features/mcp/schemas"
import { PARAM_LABELS } from "@/features/mcp/operation-type-labels"

export function InputRow({
  form,
  list,
  index,
  label,
  types,
  fromPath = false,
  lockedName = false,
  withExample = false,
  onRemove,
}: {
  form: UseFormReturn<OperationFormValues>
  list: "params" | "body_fields"
  index: number
  /** Satırın ekran okuyucudaki adı */
  label: string
  types: readonly ParamType[]
  /** Yoldan gelen parametre: adı yolda değişir, hep zorunlu, silinmez */
  fromPath?: boolean
  lockedName?: boolean
  withExample?: boolean
  onRemove: () => void
}) {
  const { t } = useTranslation()
  const row = `${list}.${index}` as const
  const type = useWatch({ control: form.control, name: `${row}.type` })
  const errors = list === "params" ? form.formState.errors.params?.[index] : form.formState.errors.body_fields?.[index]
  const example = list === "params" ? form.formState.errors.params?.[index]?.example : undefined
  const messages = [errors?.name, errors?.description, example].flatMap((e) => (e?.message ? [e.message] : []))
  const errorId = messages.length ? `${list}-${index}-error` : undefined
  return (
    <li aria-label={label} className="flex flex-col gap-2 py-3">
      <div className="flex flex-wrap items-center gap-2">
        <Input
          aria-label={t("Ad")}
          aria-invalid={!!errors?.name}
          aria-describedby={errorId}
          placeholder="alan_adi"
          readOnly={fromPath || lockedName}
          className="min-w-36 flex-1 font-mono read-only:bg-secondary/60"
          translate="no"
          {...form.register(`${row}.name`)}
        />
        <NativeSelect aria-label={t("Tür")} className="w-40" {...form.register(`${row}.type`)}>
          {types.map((x) => (
            <NativeSelectOption key={x} value={x}>
              {t(PARAM_LABELS[x])}
            </NativeSelectOption>
          ))}
        </NativeSelect>
        <label className="flex min-h-8 items-center gap-2 text-sm max-md:min-h-11">
          <input
            type="checkbox"
            className="size-4 accent-[var(--primary)]"
            disabled={fromPath}
            {...form.register(`${row}.required`)}
          />
          {t("Zorunlu")}
        </label>
        {!fromPath && (
          <Button
            type="button"
            size="icon"
            variant="ghost"
            className="max-md:size-11"
            onClick={onRemove}
            aria-label={t("Satırı sil")}
          >
            <XIcon aria-hidden />
          </Button>
        )}
      </div>
      <div className="flex flex-wrap gap-2">
        <Input
          aria-label={t("Açıklama")}
          aria-invalid={!!errors?.description}
          aria-describedby={errorId}
          placeholder={t("Ne yazılmalı?")}
          className="min-w-48 flex-2"
          {...form.register(`${row}.description`)}
        />
        {withExample &&
          (type === "boolean" ? (
            <NativeSelect
              aria-label={t("Örnek değer")}
              className="min-w-32 flex-1"
              {...form.register(`params.${index}.example`)}
            >
              <NativeSelectOption value="">{t("Örnek yok")}</NativeSelectOption>
              <NativeSelectOption value="true">{t("Evet")}</NativeSelectOption>
              <NativeSelectOption value="false">{t("Hayır")}</NativeSelectOption>
            </NativeSelect>
          ) : (
            <Input
              aria-label={t("Örnek değer")}
              aria-invalid={!!example}
              aria-describedby={errorId}
              placeholder={t("Örnek değer")}
              className="min-w-32 flex-1"
              {...form.register(`params.${index}.example`)}
            />
          ))}
      </div>
      {messages.length > 0 && (
        <p id={errorId} className="text-xs text-destructive">
          {messages.map((m) => t(m)).join(" ")}
        </p>
      )}
    </li>
  )
}
