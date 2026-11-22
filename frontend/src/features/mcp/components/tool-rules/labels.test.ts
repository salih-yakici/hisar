import { describe, expect, it } from "vitest"

import type { ToolRuleCondition } from "../../types"
import { badNumber, conditionInvalid, schemaFields, valueText } from "./labels"

const cond = (patch: Partial<ToolRuleCondition>): ToolRuleCondition => ({
  field: "amount",
  op: "eq",
  value: "",
  ...patch,
})

describe("kural yardımcıları", () => {
  it("şema alanları iç içe noktayla, derinlik sınırıyla önerilir", () => {
    const schema = {
      properties: {
        amount: { type: "number" },
        owner: { properties: { email: { type: "string" } } },
      },
    }
    expect(schemaFields(schema)).toEqual(["amount", "owner", "owner.email"])
    expect(schemaFields(null)).toEqual([])
    expect(schemaFields({ type: "object" })).toEqual([])
    const deep = {
      properties: { a: { properties: { b: { properties: { c: { properties: { d: { properties: { e: {} } } } } } } } } },
    }
    expect(schemaFields(deep)).toEqual(["a", "a.b", "a.b.c", "a.b.c.d"])
  })

  it("liste değeri virgülle metne döner; boş değer boş metin", () => {
    expect(valueText(["a", "b"])).toBe("a, b")
    expect(valueText("x")).toBe("x")
    expect(valueText(null)).toBe("")
  })

  it("en çok / en az koşulunda değer sayı olmalı; ondalık virgül kabul", () => {
    expect(badNumber(cond({ op: "gte", value: "5,5" }))).toBe(false)
    expect(badNumber(cond({ op: "lte", value: "10" }))).toBe(false)
    expect(badNumber(cond({ op: "gte", value: "beş" }))).toBe(true)
    expect(badNumber(cond({ op: "eq", value: "beş" }))).toBe(false)
  })

  it("koşul eksikse geçersiz: alan boş, değer isteyen işleçte değer boş", () => {
    expect(conditionInvalid(cond({ field: " ", value: "x" }))).toBe(true)
    expect(conditionInvalid(cond({ op: "contains", value: "  " }))).toBe(true)
    expect(conditionInvalid(cond({ op: "exists", value: "" }))).toBe(false)
    expect(conditionInvalid(cond({ op: "missing", value: null }))).toBe(false)
    expect(conditionInvalid(cond({ op: "gte", value: "x" }))).toBe(true)
    expect(conditionInvalid(cond({ op: "in", value: "a, b" }))).toBe(false)
  })
})
