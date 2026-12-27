/** "Asistanın göreceği araç": formdan gönderilecek tanımın özeti. */
import { useTranslation } from "react-i18next"

import { StatusBadge } from "@/components/shared/status-badge"
import { bodyFields } from "@/features/mcp/body-fields"
import { KINDS } from "@/features/mcp/components/api-connection/operation-picker"
import { bodySchema, type ParamType, usedParams } from "@/features/mcp/operation-draft"
import type { OperationFormValues } from "@/features/mcp/schemas"
import type { ApiOperation } from "@/features/mcp/types"
import { fieldTypeText, PARAM_LABELS } from "@/features/mcp/operation-type-labels"

export function ToolPreview({
  name,
  values,
  current,
}: {
  name: string
  values: OperationFormValues
  current: ApiOperation | null
}) {
  const { t } = useTranslation()
  const typeText = (type: ParamType) => t(PARAM_LABELS[type])
  const schema = bodySchema(values, current)
  const rows = [
    ...usedParams(values).map((p, i) => ({
      key: `${p.in}-${i}`,
      name: p.name,
      type: typeText(p.type),
      required: p.required,
      depth: 0,
    })),
    ...(schema ? bodyFields(schema) : []).map((f) => ({ ...f, key: f.pointer, type: fieldTypeText(f) })),
  ].filter((r) => r.name)
  return (
    <aside
      aria-label={t("Asistanın göreceği araç")}
      className="flex h-fit flex-col gap-3 rounded-xl border bg-secondary/40 p-4 md:sticky md:top-0"
    >
      <h3 className="text-sm font-medium">{t("Asistanın göreceği araç")}</h3>
      <div className="flex flex-wrap items-start justify-between gap-2">
        <span className="min-w-0 font-mono text-label font-medium break-all" translate="no">
          {name}
        </span>
        <StatusBadge tone={KINDS[values.kind].tone}>{t(KINDS[values.kind].label)}</StatusBadge>
      </div>
      <p className="text-label break-words text-muted-foreground">
        {values.description.trim() || t("Açıklama bekleniyor")}
      </p>
      {rows.length > 0 && (
        <ul className="flex flex-col gap-1.5 text-label">
          {rows.map((r) => (
            <li key={r.key} className="break-words" style={{ paddingLeft: `${r.depth}rem` }}>
              <span className="font-mono" translate="no">
                {r.name}
              </span>{" "}
              <span className="text-muted-foreground">
                {r.type}
                {r.required && `, ${t("zorunlu")}`}
              </span>
            </li>
          ))}
        </ul>
      )}
    </aside>
  )
}
