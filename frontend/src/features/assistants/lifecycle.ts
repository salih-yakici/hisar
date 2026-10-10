import type { Definition } from "./types"

/** Yaşam döngüsü (ADR-043): iki tanım arasındaki fark — yayın penceresi ve sürüm karşılaştırması gösterir. */
export type ListChange = { added: string[]; removed: string[] }
export type SettingChange = {
  field: "model" | "temperature" | "output_format" | "stream" | "mcp_write" | "max_tool_calls"
  from: string
  to: string
}
export type PromptLine = { kind: "same" | "added" | "removed"; text: string }

export type DefinitionDiff = {
  prompt: PromptLine[] | null // null: talimat aynı
  tools: ListChange
  skills: ListChange
  mcp: ListChange
  collections: ListChange
  settings: SettingChange[]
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
  "mcp_write",
  "max_tool_calls",
]

/** Satır farkı (LCS): talimatlar kısa (birkaç KB), karesel tablo yeterli. */
export function lineDiff(before: string, after: string): PromptLine[] {
  const a = before.split("\n")
  const b = after.split("\n")
  const n = a.length
  const m = b.length
  const lcs = Array.from({ length: n + 1 }, () => new Array<number>(m + 1).fill(0))
  for (let i = n - 1; i >= 0; i--)
    for (let j = m - 1; j >= 0; j--)
      lcs[i][j] = a[i] === b[j] ? lcs[i + 1][j + 1] + 1 : Math.max(lcs[i + 1][j], lcs[i][j + 1])
  const out: PromptLine[] = []
  let i = 0
  let j = 0
  while (i < n && j < m) {
    if (a[i] === b[j]) {
      out.push({ kind: "same", text: a[i] })
      i++
      j++
    } else if (lcs[i + 1][j] >= lcs[i][j + 1]) out.push({ kind: "removed", text: a[i++] })
    else out.push({ kind: "added", text: b[j++] })
  }
  while (i < n) out.push({ kind: "removed", text: a[i++] })
  while (j < m) out.push({ kind: "added", text: b[j++] })
  return out
}

export function diffDefinitions(
  before: { definition: Definition; collection_ids: readonly string[] },
  after: { definition: Definition; collection_ids: readonly string[] }
): DefinitionDiff {
  const a = before.definition
  const b = after.definition
  const prompt = a.system_prompt === b.system_prompt ? null : lineDiff(a.system_prompt, b.system_prompt)
  const settings = SETTINGS.flatMap((field) => {
    const from = String(a[field] ?? "")
    const to = String(b[field] ?? "")
    return from === to ? [] : [{ field, from, to }]
  })
  const diff = {
    prompt,
    tools: listChange(a.tools, b.tools),
    skills: listChange(a.skills, b.skills),
    mcp: listChange(a.mcp, b.mcp),
    collections: listChange(before.collection_ids, after.collection_ids),
    settings,
  }
  const lists = [diff.tools, diff.skills, diff.mcp, diff.collections]
  return { ...diff, empty: !prompt && !settings.length && lists.every((l) => !l.added.length && !l.removed.length) }
}
