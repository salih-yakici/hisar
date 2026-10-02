import { describe, expect, it } from "vitest"

import { createKeySchema, toCreateBody } from "./schemas"

const parse = (v: Partial<Record<"name" | "max_budget" | "rpm_limit", string>>) =>
  createKeySchema.safeParse({ name: "", max_budget: "", rpm_limit: "", ...v })

describe("anahtar oluşturma şeması", () => {
  it("boş sınırlar null gider (sınırsız)", () => {
    const r = parse({ name: "uretim" })
    expect(r.success && toCreateBody(r.data)).toEqual({ name: "uretim", max_budget: null, rpm_limit: null })
  })

  it("virgüllü bütçe ve tam sayı hız sınırı kabul edilir", () => {
    const r = parse({ name: "crm v2", max_budget: "12,5", rpm_limit: "60" })
    expect(r.success && toCreateBody(r.data)).toEqual({ name: "crm v2", max_budget: 12.5, rpm_limit: 60 })
  })

  it.each([
    [{ name: "" }, "name"],
    [{ name: "-kotu" }, "name"],
    [{ name: "çay" }, "name"],
    [{ name: "a", max_budget: "-1" }, "max_budget"],
    [{ name: "a", max_budget: "abc" }, "max_budget"],
    [{ name: "a", rpm_limit: "1.5" }, "rpm_limit"],
    [{ name: "a", rpm_limit: "0" }, "rpm_limit"],
  ])("%j → %s hatası", (input, field) => {
    const r = parse(input)
    expect(r.success).toBe(false)
    expect(r.error?.issues[0]?.path).toEqual([field])
  })
})
