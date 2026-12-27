import { lineDiff, type PromptLine } from "@/lib/line-diff"

import { translate } from "@/lib/i18n"
import type { ReasoningEffort } from "@/lib/models/reasoning"

import { storedPlanMode, storedWorkflow } from "./plan-mode"
import { DEFAULT_RETRIEVAL_MODE } from "./retrieval"
import type { Definition } from "./types"
import { writableSystems } from "./write-connections"

export { lineDiff, type PromptLine }

/** Yaşam döngüsü (ADR-043): iki tanım arasındaki fark — yayın penceresi ve sürüm karşılaştırması gösterir. */
export type ListChange = { added: string[]; removed: string[] }
export type SettingChange = {
  field:
    | "model"
    | "temperature"
    | "output_format"
    | "stream"
    | "code_exec"
    | "code_network"
    | "browser"
    | "browser_read_only"
    | "retrieval_mode"
    | "plan_mode"
    | "plan_approval"
    | "task_memory"
    | "api_write"
    | "max_tool_calls"
    | "context_keep_pct"
  from: string
  to: string
}

/** Gelişmiş ayar farkı (MAY): `null` = boş, model kendi önerisiyle. */
export type SamplingChange = { name: string; from: number | null; to: number | null }

/** Düşünme seviyesi farkı (RE): `null` = boş, model varsayılanı (gönderilmez). */
export type ReasoningChange = { from: ReasoningEffort | null; to: ReasoningEffort | null }

export type DefinitionDiff = {
  prompt: PromptLine[] | null // null: talimat aynı
  tools: ListChange
  skills: ListChange
  mcp: ListChange
  /** Yazma izni olan sistemler: saklı liste değil etkin küme (ARC) */
  write: ListChange
  auto: ListChange
  delegates: ListChange
  workflow: ListChange
  collections: ListChange
  settings: SettingChange[]
  sampling: SamplingChange[]
  reasoning: ReasoningChange | null // null: seviye aynı
  empty: boolean
}

const listChange = (before: readonly string[] = [], after: readonly string[] = []): ListChange => ({
  added: after.filter((x) => !before.includes(x)),
  removed: before.filter((x) => !after.includes(x)),
})

const SETTINGS: SettingChange["field"][] = [
  "model",
  "temperature",
  "output_format",
  "stream",
  "code_exec",
  "code_network",
  "plan_mode",
  "plan_approval",
  "task_memory",
  "browser",
  "browser_read_only",
  "retrieval_mode",
  "api_write",
  "max_tool_calls",
  "context_keep_pct",
]

function samplingChanges(a: Definition["sampling"], b: Definition["sampling"]): SamplingChange[] {
  const names = [...new Set([...Object.keys(a ?? {}), ...Object.keys(b ?? {})])].sort()
  return names.flatMap((name) => {
    const from = a?.[name] ?? null
    const to = b?.[name] ?? null
    return from === to ? [] : [{ name, from, to }]
  })
}

const reasoningChange = (from: ReasoningEffort | null, to: ReasoningEffort | null): ReasoningChange | null =>
  from === to ? null : { from, to }

/** İş akışı satırları fark için (PY K2): zorunlu satır işaretli; sıra değişimi satırın kendisini değiştirmez. */
const workflowLines = (d: Definition) =>
  storedWorkflow(d).map((w) => (w.required ? translate("{{text}} (zorunlu)", { text: w.text }) : w.text))

export function diffDefinitions(
  before: { definition: Definition; collection_ids: readonly string[] },
  after: { definition: Definition; collection_ids: readonly string[] }
): DefinitionDiff {
  const a = before.definition
  const b = after.definition
  const prompt = a.system_prompt === b.system_prompt ? null : lineDiff(a.system_prompt, b.system_prompt)
  const settings = SETTINGS.flatMap((field): SettingChange[] => {
    // Sonradan eklenen bayrak eski tanımda yok: yok = kapalı (ADR-053); arama kipi yok = varsayılan, `always` (RM K4);
    // kalan kısım yok ya da null = kurum ayarı, "" (BGD K2)
    // Plan modu anahtarsız saklı olabilir (yok = kapalı): okunuşu tek yerden (PY)
    if (field === "plan_mode") {
      const from = storedPlanMode(a)
      const to = storedPlanMode(b)
      return from === to ? [] : [{ field, from, to }]
    }
    const fallback =
      field === "retrieval_mode"
        ? DEFAULT_RETRIEVAL_MODE
        : ["code_network", "plan_approval", "task_memory", "browser", "browser_read_only"].includes(field)
          ? false
          : ""
    const from = String(a[field] ?? fallback)
    const to = String(b[field] ?? fallback)
    return from === to ? [] : [{ field, from, to }]
  })
  const diff = {
    prompt,
    tools: listChange(a.tools, b.tools),
    skills: listChange(a.skills, b.skills),
    mcp: listChange(a.mcp, b.mcp),
    write: listChange(writableSystems(a), writableSystems(b)),
    auto: listChange(a.api_auto_tools, b.api_auto_tools),
    delegates: listChange(
      (a.delegates ?? []).map((d) => `${d.assistant}: ${d.when}`),
      (b.delegates ?? []).map((d) => `${d.assistant}: ${d.when}`)
    ),
    workflow: listChange(workflowLines(a), workflowLines(b)),
    collections: listChange(before.collection_ids, after.collection_ids),
    settings,
    sampling: samplingChanges(a.sampling, b.sampling),
    reasoning: reasoningChange(a.reasoning_effort ?? null, b.reasoning_effort ?? null),
  }
  const lists = [
    diff.tools,
    diff.skills,
    diff.mcp,
    diff.write,
    diff.auto,
    diff.delegates,
    diff.workflow,
    diff.collections,
  ]
  const same = !prompt && !settings.length && !diff.sampling.length && !diff.reasoning
  return { ...diff, empty: same && lists.every((l) => !l.added.length && !l.removed.length) }
}
