import { describe, expect, it } from "vitest"

import { distinctModels } from "@/lib/models/distinct"

const m = (role: string, name: string) => ({ role, name, context: 65536 })

describe("distinctModels", () => {
  it("aynı modele giden rolleri tek satır gösterir", () => {
    const list = [m("strong", "hisar-qwen3.8-27b"), m("medium", "hisar-qwen3.8-27b")]
    expect(distinctModels(list, "strong").map((x) => x.role)).toEqual(["strong"])
  })

  it("seçili rol gruptaki ilk rol değilse onu korur", () => {
    const list = [m("strong", "hisar-qwen3.8-27b"), m("medium", "hisar-qwen3.8-27b")]
    expect(distinctModels(list, "medium").map((x) => x.role)).toEqual(["medium"])
  })

  it("farklı modeller olduğu gibi kalır", () => {
    const list = [m("strong", "hisar-qwen2.5-14b"), m("medium", "hisar-qwen2.5-7b")]
    expect(distinctModels(list, "strong")).toEqual(list)
  })
})
