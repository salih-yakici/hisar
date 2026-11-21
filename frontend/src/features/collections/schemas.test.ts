import { describe, expect, it } from "vitest"

import { collectionSchema, collectionSchemaFor, isAcceptedFile } from "./schemas"
import { statusDetail } from "./status"

describe("koleksiyon formu", () => {
  const levels = { allowed_groups: [], view_groups: [], edit_groups: [], delete_groups: [] }

  it("boş açıklama null, kademe listeleri yol olarak kalır (YT3)", () => {
    const r = collectionSchema.safeParse({
      ...levels,
      name: " İK ",
      description: "  ",
      allowed_groups: ["ik", "departman/hukuk"],
      api_access: true,
    })
    expect(r.success && r.data).toEqual({
      ...levels,
      name: "İK",
      description: null,
      allowed_groups: ["ik", "departman/hukuk"],
      api_access: true,
    })
  })

  it("ad zorunlu, grup yolu kuralı", () => {
    expect(collectionSchema.safeParse({ ...levels, name: "", description: "", api_access: false }).success).toBe(false)
    const bad = { ...levels, name: "a", description: "", edit_groups: ["çağrı"], api_access: false }
    expect(collectionSchema.safeParse(bad).success).toBe(false)
  })

  it("kademe başına grup sınırı kurumun kısıtından (resource_groups_max)", () => {
    const value = { ...levels, name: "a", description: "", view_groups: ["a", "b", "c"], api_access: false }
    expect(collectionSchemaFor(3).safeParse(value).success).toBe(true)
    const r = collectionSchemaFor(2).safeParse(value)
    expect(r.success).toBe(false)
    expect(r.error?.issues[0].message).toBe("Bir listede en fazla 2 grup olabilir.")
  })
})

describe("dosya ön denetimi ve sıra metni", () => {
  it("uzantı", () => {
    expect(isAcceptedFile("Sözleşme.PDF")).toBe(true)
    expect(isAcceptedFile("eski.doc")).toBe(false)
  })

  it("sıra", () => {
    expect(statusDetail({ status: "pending", queue_position: 1 })).toBe("Sıradaki")
    expect(statusDetail({ status: "pending", queue_position: 4 })).toBe("Önünde 3 doküman var")
    expect(statusDetail({ status: "ready", queue_position: null })).toBeNull()
  })
})
