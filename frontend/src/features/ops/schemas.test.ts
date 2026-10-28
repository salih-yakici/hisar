import { describe, expect, it } from "vitest"

import {
  billingSchema,
  discountOf,
  templateFormSchema,
  templateFormValues,
  toBillingBody,
  toTemplateDocument,
} from "./schemas"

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

describe("şablon kartı formu (SK)", () => {
  const draft = { slug: "satin-alma", name: "Eski", model: "medium", tools: ["search_documents"], skills: ["x"] }
  it("form alanları taslağın öteki alanlarını korur, örnek sorular satırdan", () => {
    const v = {
      ...templateFormValues(draft),
      name: " Satın alma ",
      example_questions: "Teklif?\n\n Süre? ",
      system_prompt: "Kısa",
    }
    expect(toTemplateDocument(draft, v)).toEqual({
      ...draft,
      name: "Satın alma",
      description: "",
      category: "Genel",
      example_questions: ["Teklif?", "Süre?"],
      system_prompt: "Kısa",
    })
  })
  it("yeni şablon model strong ile başlar; kısa ad biçimi denetlenir", () => {
    const v = {
      slug: "yeni-sablon",
      name: "Yeni",
      description: "D",
      category: "",
      example_questions: "",
      system_prompt: "T",
    }
    expect(toTemplateDocument(undefined, v).model).toBe("strong")
    expect(templateFormSchema.safeParse(v).success).toBe(true)
    expect(templateFormSchema.safeParse({ ...v, slug: "Yeni Şablon" }).success).toBe(false)
    expect(templateFormSchema.safeParse({ ...v, system_prompt: " " }).success).toBe(false)
  })
})
