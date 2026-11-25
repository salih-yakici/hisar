/** Elle uç tanımı: yöntem, yol, parametreler, gövde, açıklama. */
import { PlusIcon, XIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select"
import { Textarea } from "@/components/ui/textarea"
import { apiManualOperationInMethodValues } from "@/lib/api-types.gen"
import { oneOf } from "@/lib/lookup"
import type { ApiManualOperation } from "../../types"

/** İşlem açıklamasının önerilen en kısa uzunluğu (model aracı açıklamadan seçer). */
const DESCRIPTION_MIN = 40

type Method = ApiManualOperation["method"]
// Elle işlem formunda HEAD sunulmaz; yeni yöntem kendiliğinden listeye girer
const METHODS = apiManualOperationInMethodValues.filter((m): m is Exclude<Method, "head"> => m !== "head")
export const emptyOp = (): ApiManualOperation => ({
  method: "get",
  path: "/",
  description: "",
  params: [],
  body: null,
  body_required: false,
})
export function ManualOperations({
  ops,
  onChange,
}: {
  ops: ApiManualOperation[]
  onChange: (ops: ApiManualOperation[]) => void
}) {
  const { t } = useTranslation()
  const set = (i: number, patch: Partial<ApiManualOperation>) =>
    onChange(ops.map((o, j) => (j === i ? { ...o, ...patch } : o)))
  return (
    <ol className="flex flex-col gap-3" aria-label={t("Uçlar")}>
      {ops.map((op, i) => {
        const n = i + 1
        return (
          <li key={i} className="flex flex-col gap-2 rounded-lg border p-3">
            <div className="flex flex-wrap items-center gap-2">
              <NativeSelect
                aria-label={t("{{n}}. ucun yöntemi", { n })}
                value={op.method}
                onChange={(e) => {
                  const method = e.target.value
                  if (oneOf(apiManualOperationInMethodValues, method)) set(i, { method })
                }}
                className="w-28"
              >
                {METHODS.map((m) => (
                  <NativeSelectOption key={m} value={m}>
                    {m.toUpperCase()}
                  </NativeSelectOption>
                ))}
              </NativeSelect>
              <Input
                aria-label={t("{{n}}. ucun yolu", { n })}
                value={op.path}
                placeholder="/stok/{kod}"
                maxLength={300}
                className="min-w-40 flex-1 font-mono"
                translate="no"
                onChange={(e) => {
                  const path = e.target.value
                  const names = [...path.matchAll(/\{([^{}/]+)\}/g)].map((m) => m[1])
                  const kept = (op.params ?? []).filter((p) => p.in !== "path" || names.includes(p.name))
                  const added = names
                    .filter((nm) => !kept.some((p) => p.in === "path" && p.name === nm))
                    .map((nm) => ({
                      name: nm,
                      in: "path" as const,
                      type: "string" as const,
                      required: true,
                      description: "",
                    }))
                  set(i, { path, params: [...kept, ...added] })
                }}
              />
              {ops.length > 1 && (
                <Button
                  type="button"
                  size="icon"
                  variant="ghost"
                  onClick={() => onChange(ops.filter((_, j) => j !== i))}
                  aria-label={t("{{n}}. ucu kaldır", { n })}
                >
                  <XIcon aria-hidden />
                </Button>
              )}
            </div>
            <Textarea
              aria-label={t("{{n}}. ucun açıklaması", { n })}
              value={op.description}
              rows={2}
              maxLength={1000}
              placeholder={t("Ne yapar, hangi girdiyle? En az {{min}} karakter: model aracı buna bakarak seçer.", {
                min: DESCRIPTION_MIN,
              })}
              onChange={(e) => set(i, { description: e.target.value })}
            />
            <Input
              aria-label={t("{{n}}. ucun sorgu parametreleri", { n })}
              value={(op.params ?? [])
                .filter((p) => p.in === "query")
                .map((p) => p.name)
                .join(", ")}
              placeholder={t("Sorgu parametreleri, virgülle (ör. depo, tarih)")}
              className="font-mono"
              translate="no"
              onChange={(e) => {
                const names = e.target.value
                  .split(",")
                  .map((x) => x.trim())
                  .filter(Boolean)
                set(i, {
                  params: [
                    ...(op.params ?? []).filter((p) => p.in !== "query"),
                    ...names.map((nm) => ({
                      name: nm,
                      in: "query" as const,
                      type: "string" as const,
                      required: false,
                      description: "",
                    })),
                  ],
                })
              }}
            />
            {op.method !== "get" && op.method !== "delete" && (
              <label className="flex items-center gap-2 text-sm">
                <input
                  type="checkbox"
                  className="size-4 accent-[var(--primary)]"
                  checked={op.body != null}
                  onChange={(e) => set(i, { body: e.target.checked ? { type: "object" } : null })}
                />
                {t("JSON gövde alır")}
              </label>
            )}
          </li>
        )
      })}
      <Button
        type="button"
        size="sm"
        variant="outline"
        className="self-start"
        onClick={() => onChange([...ops, emptyOp()])}
      >
        <PlusIcon aria-hidden /> {t("Uç ekle")}
      </Button>
    </ol>
  )
}
