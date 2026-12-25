/** Uç formunun parametreleri: yoldan gelenler kendiliğinden, sorgudakiler elle. */
import { PlusIcon } from "lucide-react"
import { useFieldArray, type UseFormReturn, useWatch } from "react-hook-form"
import { useTranslation } from "react-i18next"

import { Button } from "@/components/ui/button"
import { emptyParam, PARAM_TYPES, type ParamType, usedParams } from "@/features/mcp/operation-draft"
import type { OperationFormValues } from "@/features/mcp/schemas"
import type { ApiOperation } from "@/features/mcp/types"
import { InputRow } from "./input-row"

const LISTED = PARAM_TYPES.filter((x) => x !== "")
const SCALAR = LISTED.filter((x) => !x.startsWith("array:"))

export function ParamFields({
  form,
  current,
}: {
  form: UseFormReturn<OperationFormValues>
  current: ApiOperation | null
}) {
  const { t } = useTranslation()
  const rows = useFieldArray({ control: form.control, name: "params" })
  const params = useWatch({ control: form.control, name: "params" })
  const path = useWatch({ control: form.control, name: "path" })
  const [method, kind] = useWatch({ control: form.control, name: ["method", "kind"] })
  const used = usedParams({ path, params })
  const withExample = method === "get" && kind === "read" // yalnızca okuyan GET ucu denenir
  return (
    <section className="flex flex-col gap-1">
      <h3 className="text-sm font-medium">
        {t("Parametreler")}{" "}
        <span className="text-label font-normal text-muted-foreground">
          {t("yolda {ad} yazınca kendiliğinden eklenir")}
        </span>
      </h3>
      {used.length > 0 && (
        <ul className="flex flex-col divide-y" aria-label={t("Parametreler")}>
          {rows.fields.map((row, i) => {
            const param = params.at(i)
            if (!param || !used.includes(param)) return null
            const asDocumented = current?.parameters?.some(
              (p) => p.name === row.name && p.location === row.in && p.type === null
            )
            const types: readonly ParamType[] = row.in === "path" ? SCALAR : LISTED
            return (
              <InputRow
                key={row.id}
                form={form}
                list="params"
                index={i}
                label={t("{{n}}. parametre", { n: used.indexOf(param) + 1 })}
                types={asDocumented ? ["", ...types] : types}
                fromPath={row.in === "path"}
                lockedName={asDocumented}
                withExample={withExample}
                onRemove={() => rows.remove(i)}
              />
            )
          })}
        </ul>
      )}
      {withExample && used.length > 0 && (
        <p className="text-xs text-muted-foreground">
          {t(
            "Örnek değer yalnızca “Şimdi denetle” için kullanılır, asistana gitmez. Gerçek bir kişinin bilgisini yazma."
          )}
        </p>
      )}
      <Button
        type="button"
        size="sm"
        variant="ghost"
        className="self-start"
        onClick={() => rows.append(emptyParam(), { focusName: `params.${rows.fields.length}.name` })}
      >
        <PlusIcon aria-hidden /> {t("Sorgu parametresi ekle")}
      </Button>
    </section>
  )
}
