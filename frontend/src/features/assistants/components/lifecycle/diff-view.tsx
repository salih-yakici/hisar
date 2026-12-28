/** Taslak ↔ yayın farkı: alan alan ve liste değişiklikleri. */
import { useTranslation } from "react-i18next"
import { LineDiffView } from "@/components/shared/line-diff-view"
import { StatusBadge } from "@/components/shared/status-badge"
import { useMcpConnections, useSkills } from "../../hooks/use-assistants"
import { useSettingValue } from "../../hooks/use-setting-value"
import { useCollectionChoices } from "@/lib/collections/hooks"
import type { DefinitionDiff, ListChange } from "../../lifecycle"
import { TOOLS } from "@/lib/builtin-tools"
import { DEFINITION_FIELDS, type DefinitionField } from "@/lib/definition-fields"
import { formatDecimal } from "@/lib/format"

/** Talimat satır farkı + araç / skill / bağlantı / koleksiyon / ayar değişiklikleri. */
export function DiffView({ diff }: { diff: DefinitionDiff }) {
  const { t } = useTranslation()
  const settingValue = useSettingValue()
  const skills = useSkills()
  const mcp = useMcpConnections()
  const collections = useCollectionChoices()
  if (diff.empty) return <p className="text-sm text-muted-foreground">{t("Fark yok.")}</p>
  const toolName = (n: string) => {
    const tool = TOOLS.find((x) => x.name === n)
    return tool ? t(tool.label) : n
  }
  const skillName = (s: string) => skills.data?.find((x) => x.slug === s)?.name ?? s
  const mcpName = (s: string) => mcp.data?.find((x) => x.slug === s)?.name ?? s
  const collectionName = (id: string) => collections.data?.find((x) => x.id === id)?.name ?? t("Silinmiş koleksiyon")
  const label = (field: DefinitionField) => t(DEFINITION_FIELDS[field])
  const samplingValue = (v: number | null) => (v === null ? t("Önerilen") : formatDecimal(v))
  return (
    <div className="flex flex-col gap-3 text-sm">
      <ListDiff label={label("tools")} change={diff.tools} name={toolName} />
      <ListDiff label={label("skills")} change={diff.skills} name={skillName} />
      <ListDiff label={label("mcp")} change={diff.mcp} name={mcpName} />
      <ListDiff label={label("mcp_write_connections")} change={diff.write} name={mcpName} />
      <ListDiff label={label("api_auto_tools")} change={diff.auto} name={(x) => x} />
      <ListDiff label={label("delegates")} change={diff.delegates} name={(x) => x} />
      <ListDiff label={label("workflow")} change={diff.workflow} name={(x) => x} />
      <ListDiff label={label("collections")} change={diff.collections} name={collectionName} />
      {diff.settings.map((s) => (
        <p key={s.field}>
          <span className="text-muted-foreground">{label(s.field)}: </span>
          <span className="line-through decoration-destructive/60">{settingValue(s.field, s.from)}</span> →{" "}
          <span className="font-medium">{settingValue(s.field, s.to)}</span>
        </p>
      ))}
      {diff.sampling.map((s) => (
        <p key={s.name}>
          <span className="text-muted-foreground">
            {label("sampling")} ·{" "}
            <span className="font-mono" translate="no">
              {s.name}
            </span>
            :{" "}
          </span>
          <span className="line-through decoration-destructive/60">{samplingValue(s.from)}</span> →{" "}
          <span className="font-medium">{samplingValue(s.to)}</span>
        </p>
      ))}
      {diff.reasoning && (
        <p>
          {t("Düşünme: {{from}} → {{to}}", {
            from: settingValue("reasoning_effort", diff.reasoning.from),
            to: settingValue("reasoning_effort", diff.reasoning.to),
          })}
        </p>
      )}
      {diff.content.map((field) => (
        <p key={field}>{t("{{name}} değişti", { name: label(field) })}</p>
      ))}
      {diff.prompt && <LineDiffView label={label("system_prompt")} lines={diff.prompt} />}
    </div>
  )
}
function ListDiff({ label, change, name }: { label: string; change: ListChange; name: (x: string) => string }) {
  const { t } = useTranslation()
  if (!change.added.length && !change.removed.length) return null
  return (
    <p className="flex flex-wrap items-center gap-1.5">
      <span className="text-muted-foreground">{label}:</span>
      {change.added.map((x) => (
        <StatusBadge key={`+${x}`} tone="success">
          {t("+ {{name}}", { name: name(x) })}
        </StatusBadge>
      ))}
      {change.removed.map((x) => (
        <StatusBadge key={`-${x}`} tone="danger">
          {t("− {{name}}", { name: name(x) })}
        </StatusBadge>
      ))}
    </p>
  )
}
