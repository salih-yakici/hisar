import { lineDiff, type PromptLine } from "@/lib/line-diff"

import type { DefinitionField } from "@/lib/definition-fields"
import { translate } from "@/lib/i18n"
import { isRecord } from "@/lib/lookup"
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
    | "subtasks"
    | "user_memory"
    | "assistant_memory"
    | "guard_enabled"
    | "semantic_guard"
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
  /** Yalnız "değişti" denen alanlar: içerik ya da kimlik gösterilmez */
  content: ContentField[]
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
  "subtasks",
  "user_memory",
  "assistant_memory",
  "guard_enabled",
  "semantic_guard",
]
/** Yazılmamış (eski tanım) = kapalı (ADR-053) */
const OFF_BY_DEFAULT = [
  "code_network",
  "plan_approval",
  "task_memory",
  "browser",
  "browser_read_only",
  "subtasks",
  "user_memory",
  "assistant_memory",
]
/** Yazılmamış = açık (KS K1, KYR) */
const ON_BY_DEFAULT = ["guard_enabled", "semantic_guard"]

/** Değeri gösterilmeyen alanlar: profil kimlik (UUID), ses ve sonuç şeması iç içe nesne (IAK). */
export type ContentField = "guard_profile" | "voice" | "outcome"
const CONTENT: ContentField[] = ["guard_profile", "voice", "outcome"]

/** Karşılaştırılabilir biçim: anahtar sırası ve boş (null) alan fark sayılmaz. */
const canonical = (value: unknown): unknown =>
  Array.isArray(value)
    ? value.map(canonical)
    : isRecord(value)
      ? Object.entries(value)
          .filter(([, v]) => v != null)
          .sort(([a], [b]) => (a < b ? -1 : 1))
          .map(([key, v]) => [key, canonical(v)])
      : (value ?? null)
const sameContent = (a: unknown, b: unknown) => JSON.stringify(canonical(a)) === JSON.stringify(canonical(b))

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

type Snapshot = { definition: Definition; collection_ids?: readonly string[] }

export function diffDefinitions(before: Snapshot, after: Snapshot): DefinitionDiff {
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
        : OFF_BY_DEFAULT.includes(field)
          ? false
          : ON_BY_DEFAULT.includes(field)
            ? true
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
    collections: listChange(before.collection_ids ?? [], after.collection_ids ?? []),
    settings,
    content: CONTENT.filter((field) => !sameContent(a[field], b[field])),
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
  const same = !prompt && !settings.length && !diff.content.length && !diff.sampling.length && !diff.reasoning
  return { ...diff, empty: same && lists.every((l) => !l.added.length && !l.removed.length) }
}

/** Değişen ayar (yan yana kurma, IAK): alan ve yalnız değeri gösterilebilen ayarda ham önce / sonra. */
export type ChangedSetting = { field: string; from?: string | null; to?: string | null }

/** Değeri gösterilebilen ayarlar: izin listesi (Ş6). Listede olmayan ve sonradan eklenen alan yalnız adıyla yazılır. */
const VALUE_SHOWN: readonly string[] = [
  "model",
  "temperature",
  "stream",
  "code_exec",
  "code_network",
  "plan_approval",
  "browser",
  "browser_read_only",
  "task_memory",
  "subtasks",
  "user_memory",
  "assistant_memory",
  "guard_enabled",
  "semantic_guard",
] satisfies SettingChange["field"][]

/** Fark → değişen ayarlar: talimat, liste ve içerik alanlarında metin taşınmaz. */
export function changedSettings(diff: DefinitionDiff): ChangedSetting[] {
  const lists: [DefinitionField, ListChange][] = [
    ["tools", diff.tools],
    ["skills", diff.skills],
    ["mcp", diff.mcp],
    ["mcp_write_connections", diff.write],
    ["api_auto_tools", diff.auto],
    ["delegates", diff.delegates],
    ["workflow", diff.workflow],
    ["collections", diff.collections],
  ]
  return [
    ...(diff.prompt ? [{ field: "system_prompt" }] : []),
    ...(diff.reasoning ? [{ field: "reasoning_effort", ...diff.reasoning }] : []),
    ...diff.settings.map(({ field, from, to }) => (VALUE_SHOWN.includes(field) ? { field, from, to } : { field })),
    ...(diff.sampling.length ? [{ field: "sampling" }] : []),
    ...lists.flatMap(([field, l]) => (l.added.length || l.removed.length ? [{ field }] : [])),
    ...diff.content.map((field) => ({ field })),
  ]
}

/** Yan yana kurmanın listesi: iş akışında yalnız sıra değişse de ayar değişmiştir (fark görünümü sırayı yazmaz). */
export function changesBetween(before: Snapshot, after: Snapshot): ChangedSetting[] {
  const changed = changedSettings(diffDefinitions(before, after))
  const reordered = !sameContent(workflowLines(before.definition), workflowLines(after.definition))
  return reordered && !changed.some((c) => c.field === "workflow") ? [...changed, { field: "workflow" }] : changed
}
