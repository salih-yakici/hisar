/** Uç formunun alanları: yöntem ve yol, açıklama, parametreler, gövde, sınıf, asistanlara açma. */
import { useEffect, useId } from "react"
import { type UseFormReturn, useWatch } from "react-hook-form"
import { useTranslation } from "react-i18next"

import { FormField } from "@/components/shared/form-field"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select"
import { Switch } from "@/components/ui/switch"
import { Textarea } from "@/components/ui/textarea"
import { KINDS, kindOptions } from "@/features/mcp/components/api-connection/operation-picker"
import { pathLooksSecret } from "@/features/mcp/curl-import"
import { defaultKind, type Method, missingLength, missingPathParams, takesBody } from "@/features/mcp/operation-draft"
import { OPERATION_DESCRIPTION_MIN, type OperationFormValues } from "@/features/mcp/schemas"
import type { ApiOperation } from "@/features/mcp/types"
import { oneOf } from "@/lib/lookup"
import { BodyEditor } from "./body-editor"
import { ParamFields } from "./param-fields"

/** Araç olarak açılabilen yöntemler; belgeden gelen HEAD ya da DELETE ucunda kendi yöntemi de listelenir. */
const METHODS = ["get", "post", "put", "patch"] as const satisfies readonly Method[]

export function OperationFields({
  form,
  current,
  canOpen,
  opens,
}: {
  form: UseFormReturn<OperationFormValues>
  current: ApiOperation | null
  /** Bağlantı onaylı ve sınıf açılabilir */
  canOpen: boolean
  opens: boolean
}) {
  const { t } = useTranslation()
  const uid = useId()
  const { setFocus } = form
  const { errors } = form.formState
  const [method, path, description, kind] = useWatch({
    control: form.control,
    name: ["method", "path", "description", "kind"],
  })
  const own = form.formState.defaultValues?.method
  const methods: readonly Method[] = !own || oneOf(METHODS, own) ? METHODS : [own, ...METHODS]
  const missing = missingLength(description, OPERATION_DESCRIPTION_MIN, current?.description)
  useEffect(() => setFocus("path"), [setFocus]) // panelin içeriği değişince odak kaybolmasın
  return (
    <>
      <div className="flex flex-col gap-1.5">
        <Label htmlFor={`${uid}-path`}>{t("Yöntem ve yol")}</Label>
        <div className="flex gap-2">
          <NativeSelect
            aria-label={t("Yöntem")}
            className="w-28 shrink-0 font-mono"
            value={method}
            onChange={(e) => {
              const next = methods.find((m) => m === e.target.value)
              if (!next) return
              form.setValue("method", next, { shouldDirty: true })
              form.setValue("kind", current?.method === next ? current.kind : defaultKind(next))
            }}
          >
            {methods.map((m) => (
              <NativeSelectOption key={m} value={m}>
                {m.toUpperCase()}
              </NativeSelectOption>
            ))}
          </NativeSelect>
          <Input
            id={`${uid}-path`}
            placeholder="/stok/{urun_kodu}"
            className="min-w-0 flex-1 font-mono"
            translate="no"
            aria-invalid={!!errors.path}
            aria-describedby={errors.path ? `${uid}-path-error` : undefined}
            {...form.register("path", {
              onChange: () => {
                const { path: typed, params } = form.getValues()
                const added = missingPathParams(typed, params)
                if (added.length) form.setValue("params", [...params, ...added])
              },
            })}
          />
        </div>
        {errors.path?.message && (
          <p id={`${uid}-path-error`} className="text-xs text-destructive">
            {t(errors.path.message)}
          </p>
        )}
        {pathLooksSecret(path) && (
          <p role="status" className="rounded-lg border border-warning/30 bg-warning/10 p-3 text-label">
            {t(
              "Yolda anahtara benzeyen bir parça var. Yol asistanlara ve kurum yöneticilerine görünür; anahtarı bağlantının kimlik bilgisine yaz."
            )}
          </p>
        )}
      </div>

      <FormField
        id={`${uid}-description`}
        label={t("Ne yapar?")}
        error={errors.description?.message}
        help={
          missing > 0
            ? t("En az {{min}} karakter: model aracı buna bakarak seçer. {{left}} karakter kaldı.", {
                min: OPERATION_DESCRIPTION_MIN,
                left: missing,
              })
            : missingLength(description, OPERATION_DESCRIPTION_MIN, undefined) > 0
              ? t("Belgeden gelen kısa açıklama. Uzatırsan model aracı daha doğru seçer.")
              : t("Yeterince açıklayıcı.")
        }
      >
        {(aria) => <Textarea id={`${uid}-description`} rows={2} {...aria} {...form.register("description")} />}
      </FormField>

      <ParamFields form={form} current={current} />
      {takesBody(method, current) && <BodyEditor form={form} current={current} />}

      {defaultKind(method) !== "destructive" && (
        <FormField
          id={`${uid}-kind`}
          label={t("Sınıf")}
          help={t("Yalnızca daraltılabilir. Veri değiştiren bir GET ucunu “Yazma” yap.")}
        >
          {(aria) => (
            <NativeSelect id={`${uid}-kind`} className="w-full sm:w-56" {...aria} {...form.register("kind")}>
              {kindOptions(defaultKind(method)).map((x) => (
                <NativeSelectOption key={x} value={x}>
                  {t(KINDS[x].label)}
                </NativeSelectOption>
              ))}
            </NativeSelect>
          )}
        </FormField>
      )}

      {canOpen && (
        <div className="flex items-start gap-3 rounded-lg border p-3">
          <Switch
            id={`${uid}-open`}
            className="relative mt-0.5 after:absolute after:-inset-3.5"
            checked={opens}
            aria-describedby={`${uid}-open-help`}
            onCheckedChange={(on) => form.setValue("open", on, { shouldDirty: true })}
          />
          <div className="flex flex-col gap-0.5">
            <Label htmlFor={`${uid}-open`}>{t("Asistanlara aç")}</Label>
            <p id={`${uid}-open-help`} className="text-label text-muted-foreground">
              {kind === "read"
                ? t("Bu API'yi seçen asistanlar ucu doğrudan kullanır.")
                : t("Her işlemden önce sohbette kullanıcı onaylar. İki göz kuralı açıksa açma isteği onaya gider.")}
            </p>
          </div>
        </div>
      )}
    </>
  )
}
