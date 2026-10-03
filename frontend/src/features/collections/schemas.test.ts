import { describe, expect, it } from "vitest"

import { collectionSchema, isAcceptedFile } from "./schemas"
import { statusDetail } from "./status"

describe("koleksiyon formu", () => {
  it("boş açıklama null, gruplar ayrıştırılır", () => {
    const r = collectionSchema.safeParse({ name: " İK ", description: "  ", allowed_groups: "IK, hukuk" })
    expect(r.success && r.data).toEqual({ name: "İK", description: null, allowed_groups: ["ik", "hukuk"] })
  })

  it("ad zorunlu, grup kuralı", () => {
    expect(collectionSchema.safeParse({ name: "", description: "", allowed_groups: "" }).success).toBe(false)
    expect(collectionSchema.safeParse({ name: "a", description: "", allowed_groups: "çağrı" }).success).toBe(false)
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
