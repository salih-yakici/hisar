import { describe, expect, it } from "vitest"

import { billingSchema, discountOf, toBillingBody } from "./schemas"

describe("kurum fiyatı formu (ADR-030)", () => {
  it("indirim yüzdesi çarpana, boş bütçe sınırsıza", () => {
    expect(toBillingBody({ discount: "20", budget: "" })).toEqual({ price_factor: 0.8, monthly_budget: null })
    expect(toBillingBody({ discount: "12,5", budget: "1500,5" })).toEqual({
      price_factor: 0.875,
      monthly_budget: 1500.5,
    })
    expect(toBillingBody({ discount: "-10", budget: "0" })).toEqual({ price_factor: 1.1, monthly_budget: 0 })
    expect(discountOf(0.8)).toBe(20)
  })
  it("sınır dışı ve geçersiz değerler reddedilir", () => {
    expect(billingSchema.safeParse({ discount: "96", budget: "" }).success).toBe(false)
    expect(billingSchema.safeParse({ discount: "abc", budget: "" }).success).toBe(false)
    expect(billingSchema.safeParse({ discount: "", budget: "" }).success).toBe(false)
    expect(billingSchema.safeParse({ discount: "0", budget: "-1" }).success).toBe(false)
    expect(billingSchema.safeParse({ discount: "0", budget: "" }).success).toBe(true)
  })
})
