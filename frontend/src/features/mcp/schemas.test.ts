import { describe, expect, it } from "vitest"

import { mcpCredentialsInAuthAnyOf0Values } from "@/lib/api-types.gen"
import { nonNullValues } from "@/lib/enum-map"
import { mcpConnectSchemaFor, mcpCredentialsSchemaFor, toolRuleSchemaFor, type ToolRuleFormValues } from "./schemas"
import type { McpCard } from "./types"

const RULE: ToolRuleFormValues = {
  name: "Tutar sınırı",
  connection: "crm",
  tool: "*",
  conditions: [],
  effect: "deny",
  message: "",
  assistants: [],
  channels: [],
  approvers: [],
}
const rule = toolRuleSchemaFor({ writable: false, autoable: false })
const condition = (c: Partial<ToolRuleFormValues["conditions"][number]>) =>
  rule.safeParse({ ...RULE, conditions: [{ field: "amount", op: "eq", value: "", ...c }] }).success

describe("toolRuleSchemaFor", () => {
  it("koşul eksikse geçersiz: alan boş, değer isteyen işleçte değer boş, sayı isteyende sayı değil", () => {
    expect(condition({ field: " ", value: "x" })).toBe(false)
    expect(condition({ op: "contains", value: "  " })).toBe(false)
    expect(condition({ op: "exists", value: "" })).toBe(true)
    expect(condition({ op: "missing", value: "" })).toBe(true)
    expect(condition({ op: "gte", value: "x" })).toBe(false)
    expect(condition({ op: "gte", value: "5,5" })).toBe(true)
    expect(condition({ op: "in", value: "a, b" })).toBe(true)
  })

  it("onay isteyen etki yalnızca onaylı yazma aracında, kendisi yapsın yalnızca tek araçta", () => {
    expect(rule.safeParse({ ...RULE, effect: "approve" }).success).toBe(false)
    expect(
      toolRuleSchemaFor({ writable: true, autoable: false }).safeParse({ ...RULE, effect: "approve" }).success
    ).toBe(true)
    expect(toolRuleSchemaFor({ writable: true, autoable: false }).safeParse({ ...RULE, effect: "auto" }).success).toBe(
      false
    )
  })
})

const CONNECT = {
  name: "Jira",
  url: "",
  mode: "tenant",
  auth: "bearer",
  user: "",
  secret: "s",
  context: "",
  accepted: false,
  client: { client_id: "", client_secret: "", authorization_endpoint: "", token_endpoint: "", scopes: "" },
} as const

describe("mcpConnectSchemaFor", () => {
  it("katalog kartı: adres karttan, bağlam ve veri çıkışı onayı karta göre zorunlu", () => {
    const card = { url: "https://mcp.test", context_required: true, data_leaves: true } as unknown as McpCard
    const schema = mcpConnectSchemaFor(card)
    expect(schema.safeParse(CONNECT).success).toBe(false)
    expect(schema.safeParse({ ...CONNECT, context: "site", accepted: true }).success).toBe(true)
    expect(mcpConnectSchemaFor(null).safeParse(CONNECT).success).toBe(false)
  })

  it("kullanıcı kipinde kurum sırrı istenmez; basic'te kullanıcı adı iki nokta içermez", () => {
    const schema = mcpConnectSchemaFor(null)
    const base = { ...CONNECT, url: "https://mcp.test", secret: "" }
    expect(schema.safeParse(base).success).toBe(false)
    expect(schema.safeParse({ ...base, mode: "user" }).success).toBe(true)
    expect(schema.safeParse({ ...base, auth: "basic", user: "a:b", secret: "k" }).success).toBe(false)
    expect(schema.safeParse({ ...base, auth: "basic", user: "a@b.test", secret: "k" }).success).toBe(true)
  })
})

describe("mcpCredentialsSchemaFor (EN2 3i)", () => {
  const schema = mcpCredentialsSchemaFor(null)

  it("kimlik türü McpCredentialsIn kümesinden: her değer kabul", () => {
    for (const auth of nonNullValues(mcpCredentialsInAuthAnyOf0Values))
      expect(schema.safeParse({ auth, user: "kullanici", secret: "anahtar" }).success).toBe(true)
  })

  it("null kimlik türü formda reddedilir", () => {
    expect(schema.safeParse({ auth: null, user: "kullanici", secret: "anahtar" }).success).toBe(false)
  })
})
