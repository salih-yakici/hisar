import { describe, expect, it } from "vitest"

import { diffDefinitions, lineDiff } from "./lifecycle"
import type { Definition } from "./types"

const base: Definition = {
  model: "strong",
  temperature: 0.2,
  output_format: "markdown",
  stream: true,
  mcp_write: false,
  code_exec: false,
  code_network: false,
  subtasks: false,
  user_memory: false,
  assistant_memory: false,
  plan_approval: false,
  task_memory: false,
  browser: false,
  browser_read_only: false,
  retrieval_mode: "always",
  api_write: "off",
  max_tool_calls: 4,
  system_prompt: "Kısa cevap ver.\nKaynak göster.",
  tools: ["search_documents"],
  skills: [],
  mcp: [],
}

describe("diffDefinitions", () => {
  it("yazma farkı etkin kümeden: eski asistanda kapatılan sistem; aynı küme fark sayılmaz (ARC)", () => {
    const old: Definition = { ...base, mcp: ["jira", "erp"], mcp_write: true }
    const diff = (after: Definition) =>
      diffDefinitions({ definition: old, collection_ids: [] }, { definition: after, collection_ids: [] })
    expect(diff({ ...old, mcp_write_connections: ["erp"] }).write).toEqual({ added: [], removed: ["jira"] })
    expect(diff({ ...old, mcp_write_connections: ["erp", "jira"] }).empty).toBe(true)
  })

  it("gelişmiş ayar farkı adıyla; yok ile boş aynı (MAY)", () => {
    const before = { definition: { ...base, sampling: { top_k: 20 } }, collection_ids: [] }
    const after = { definition: { ...base, sampling: { top_k: 40, top_p: 0.8 } }, collection_ids: [] }
    const d = diffDefinitions(before, after)
    expect(d.sampling).toEqual([
      { name: "top_k", from: 20, to: 40 },
      { name: "top_p", from: null, to: 0.8 },
    ])
    expect(d.empty).toBe(false)
    const none = diffDefinitions(
      { definition: base, collection_ids: [] },
      { definition: { ...base, sampling: {} }, collection_ids: [] }
    )
    expect(none.empty).toBe(true)
  })

  it("düşünme seviyesi farkı; yok ile null aynı (RE)", () => {
    const d = diffDefinitions(
      { definition: base, collection_ids: [] },
      { definition: { ...base, reasoning_effort: "high" }, collection_ids: [] }
    )
    expect(d.reasoning).toEqual({ from: null, to: "high" })
    expect(d.empty).toBe(false)
    const same = diffDefinitions(
      { definition: base, collection_ids: [] },
      { definition: { ...base, reasoning_effort: null }, collection_ids: [] }
    )
    expect(same.reasoning).toBeNull()
    expect(same.empty).toBe(true)
  })

  it("aynı tanım boş fark verir", () => {
    expect(
      diffDefinitions({ definition: base, collection_ids: ["a"] }, { definition: base, collection_ids: ["a"] }).empty
    ).toBe(true)
  })

  it("talimat, liste ve ayar değişikliklerini ayırır", () => {
    const next = {
      ...base,
      system_prompt: "Kısa cevap ver.\nTürkçe yaz.",
      tools: ["calculate"],
      model: "medium" as const,
      mcp: ["jira"],
    }
    const d = diffDefinitions({ definition: base, collection_ids: ["a"] }, { definition: next, collection_ids: ["b"] })
    expect(d.empty).toBe(false)
    expect(d.tools).toEqual({ added: ["calculate"], removed: ["search_documents"] })
    expect(d.mcp.added).toEqual(["jira"])
    expect(d.collections).toEqual({ added: ["b"], removed: ["a"] })
    expect(d.settings).toEqual([{ field: "model", from: "strong", to: "medium" }])
    expect(d.prompt).toEqual([
      { kind: "same", text: "Kısa cevap ver." },
      { kind: "removed", text: "Kaynak göster." },
      { kind: "added", text: "Türkçe yaz." },
    ])
  })
})

describe("diffDefinitions › özetten sonra kalan kısım (BGD)", () => {
  const diff = (a: Definition, b: Definition) =>
    diffDefinitions({ definition: a, collection_ids: [] }, { definition: b, collection_ids: [] })

  it("değer değişince satır olur; yok ve null aynı (kurum ayarı) sayılır", () => {
    expect(diff(base, { ...base, context_keep_pct: 30 }).settings).toEqual([
      { field: "context_keep_pct", from: "", to: "30" },
    ])
    expect(diff({ ...base, context_keep_pct: 30 }, { ...base, context_keep_pct: null }).settings).toEqual([
      { field: "context_keep_pct", from: "30", to: "" },
    ])
    expect(diff(base, { ...base, context_keep_pct: null }).empty).toBe(true)
  })
})

describe("lineDiff", () => {
  it("baştan ve sondan eklemeyi bulur", () => {
    expect(lineDiff("b", "a\nb\nc").map((l) => l.kind)).toEqual(["added", "same", "added"])
  })
})

describe("diffDefinitions › internet erişimi (ADR-053)", () => {
  it("eski tanımda olmayan bayrak kapalı sayılır; açılınca fark olur", () => {
    const old = { ...base } as Partial<Definition>
    delete old.code_network
    const same = diffDefinitions(
      { definition: old as Definition, collection_ids: [] },
      { definition: base, collection_ids: [] }
    )
    expect(same.empty).toBe(true)
    const on = diffDefinitions(
      { definition: base, collection_ids: [] },
      { definition: { ...base, code_exec: true, code_network: true }, collection_ids: [] }
    )
    expect(on.settings.map((s) => s.field)).toEqual(["code_exec", "code_network"])
  })
})

describe("diffDefinitions › arama kipi (RM)", () => {
  it("eski tanımda kip yok = varsayılan (always); başka kipe geçiş fark satırı olur", () => {
    const old = { ...base } as Partial<Definition>
    delete old.retrieval_mode
    const same = diffDefinitions(
      { definition: old as Definition, collection_ids: [] },
      { definition: base, collection_ids: [] }
    )
    expect(same.empty).toBe(true)
    const changed = diffDefinitions(
      { definition: old as Definition, collection_ids: [] },
      { definition: { ...base, retrieval_mode: "routed" }, collection_ids: [] }
    )
    expect(changed.settings).toEqual([{ field: "retrieval_mode", from: "always", to: "routed" }])
  })
})

describe("diffDefinitions › plan (PY)", () => {
  const diff = (a: Partial<Definition>, b: Partial<Definition>) =>
    diffDefinitions(
      { definition: { ...base, ...a }, collection_ids: [] },
      { definition: { ...base, ...b }, collection_ids: [] }
    )

  it("anahtarsız mod ile off aynı", () => {
    expect(diff({}, { plan_mode: "off" }).empty).toBe(true)
  })

  it("mod, plan onayı ve iş akışı farkı; zorunlu satır işaretli", () => {
    const d = diff(
      { workflow: [{ text: "Bülteni oku", required: false }] },
      { plan_mode: "always", plan_approval: true, workflow: [{ text: "Bülteni oku", required: true }] }
    )
    expect(d.settings).toEqual([
      { field: "plan_mode", from: "off", to: "always" },
      { field: "plan_approval", from: "false", to: "true" },
    ])
    expect(d.workflow).toEqual({ added: ["Bülteni oku (zorunlu)"], removed: ["Bülteni oku"] })
  })
})

describe("diffDefinitions › sekiz alan (IAK)", () => {
  const diff = (a: Partial<Definition>, b: Partial<Definition>) =>
    diffDefinitions({ definition: { ...base, ...a } }, { definition: { ...base, ...b } })

  it.each(["subtasks", "user_memory", "assistant_memory"] as const)("%s: yok = kapalı", (field) => {
    expect(diff({ [field]: undefined }, {}).empty).toBe(true)
    expect(diff({}, { [field]: true }).settings).toEqual([{ field, from: "false", to: "true" }])
  })

  it.each(["guard_enabled", "semantic_guard"] as const)("%s: yok = açık", (field) => {
    expect(diff({}, { [field]: true }).empty).toBe(true)
    expect(diff({}, { [field]: false }).settings).toEqual([{ field, from: "true", to: "false" }])
  })

  it.each([
    ["guard_profile", "p1", "p2"],
    ["voice", { greeting: "a" }, { greeting: "b" }],
    ["outcome", { name: "a", record_when: null }, { name: "a", record_when: { field: "x", equals: true } }],
  ])("%s: yalnız adı; null ile yok aynı", (field, from, to) => {
    const changed = diff({ [field]: from }, { [field]: to })
    expect(changed.content).toEqual([field])
    expect(changed.empty).toBe(false)
    expect(diff({}, { [field]: null }).empty).toBe(true)
  })

  it("iç içe alanda anahtar sırası ve boş alan fark değil", () => {
    const a = { outcome: { name: "a", enabled: true, record_when: null } } as unknown as Partial<Definition>
    const b = { outcome: { enabled: true, name: "a" } } as unknown as Partial<Definition>
    expect(diff(a, b).empty).toBe(true)
  })
})
