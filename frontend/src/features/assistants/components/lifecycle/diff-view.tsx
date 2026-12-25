/** Taslak ↔ yayın farkı: alan alan ve liste değişiklikleri. */
import { useModelLabel } from "@/lib/models/hooks"
import { useTranslation } from "react-i18next"
import { LineDiffView } from "@/components/shared/line-diff-view"
import { StatusBadge } from "@/components/shared/status-badge"
import { useMcpConnections, useSkills } from "../../hooks/use-assistants"
import { useCollectionChoices } from "@/lib/collections/hooks"
import type { DefinitionDiff, ListChange } from "../../lifecycle"
import { TOOLS } from "@/lib/builtin-tools"
import { planModeLabel } from "../../plan-mode"
import { retrievalLabel } from "../../retrieval"
import { lookup } from "@/lib/lookup"
import { formatDecimal } from "@/lib/format"
import { REASONING, type ReasoningEffort } from "@/lib/models/reasoning"

/** Talimat satır farkı + araç / skill / bağlantı / koleksiyon / ayar değişiklikleri. */
export function DiffView({ diff }: { diff: DefinitionDiff }) {
  const modelLabel = useModelLabel()
  const { t } = useTranslation()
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
  const settingLabel = {
    model: t("Model"),
    temperature: t("Yaratıcılık (temperature)"),
    output_format: t("Çıktı biçimi"),
    stream: t("Akış"),
    code_exec: t("Kod çalıştırma"),
    code_network: t("İnternete çıkabilir"),
    plan_mode: t("Plan modu"),
    subtasks: t("İşi alt görevlere böl"),
    user_memory: t("Kullanıcı belleği"),
    assistant_memory: t("Asistan belleği"),
    plan_approval: t("Planı önce bana sor"),
    task_memory: t("Görev belleği"),
    browser: t("Web tarayıcısı"),
    browser_read_only: t("Tarayıcıda yalnızca okuma"),
    retrieval_mode: t("Arama kipi"),
    api_write: t("API'de yazma"),
    max_tool_calls: t("Araç turu sınırı"),
    context_keep_pct: t("Özetten sonra aynen kalan kısım (%)"),
  } as const
  const settingValue = (field: string, v: string) => {
    if (field === "model") return modelLabel(v)
    if (field === "output_format") return v === "text" ? t("Düz metin") : t("Biçimli (markdown)")
    if (field === "retrieval_mode") return t(retrievalLabel(v))
    if (field === "plan_mode") return t(planModeLabel(v))
    if (field === "context_keep_pct" && v === "") return t("Kurum ayarı")
    if (v === "true") return t("Açık")
    if (v === "false") return t("Kapalı")
    return v
  }
  const samplingValue = (v: number | null) => (v === null ? t("Önerilen") : formatDecimal(v))
  const reasoningValue = (v: ReasoningEffort | null) => (v === null ? t("Model varsayılanı") : t(REASONING[v]))
  return (
    <div className="flex flex-col gap-3 text-sm">
      <ListDiff label={t("Araçlar")} change={diff.tools} name={toolName} />
      <ListDiff label={t("Skill'ler")} change={diff.skills} name={skillName} />
      <ListDiff label={t("Bağlı sistemler")} change={diff.mcp} name={mcpName} />
      <ListDiff label={t("Onaylı yazma")} change={diff.write} name={mcpName} />
      <ListDiff label={t("API'de otomatik araçlar")} change={diff.auto} name={(x) => x} />
      <ListDiff label={t("Alt asistanlar")} change={diff.delegates} name={(x) => x} />
      <ListDiff label={t("İş akışı")} change={diff.workflow} name={(x) => x} />
      <ListDiff label={t("Bilgi tabanı")} change={diff.collections} name={collectionName} />
      {diff.settings.map((s) => (
        <p key={s.field}>
          <span className="text-muted-foreground">{lookup(settingLabel, s.field)}: </span>
          <span className="line-through decoration-destructive/60">{settingValue(s.field, s.from)}</span> →{" "}
          <span className="font-medium">{settingValue(s.field, s.to)}</span>
        </p>
      ))}
      {diff.sampling.map((s) => (
        <p key={s.name}>
          <span className="text-muted-foreground">
            {t("Gelişmiş")} ·{" "}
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
            from: reasoningValue(diff.reasoning.from),
            to: reasoningValue(diff.reasoning.to),
          })}
        </p>
      )}
      {diff.prompt && <LineDiffView label={t("Talimat")} lines={diff.prompt} />}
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
