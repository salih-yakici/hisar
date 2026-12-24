import { describe, expect, it } from "vitest"

import { reasoningEffortValues } from "@/lib/api-types.gen"
import {
  REASONING,
  reasoningField,
  reasoningForModel,
  reasoningOf,
  reasoningSpecFor,
  type ReasoningSpec,
} from "@/lib/models/reasoning"

const QWEN4: ReasoningSpec = { levels: ["none", "low", "high", "xhigh"], default: "none", suggested: "high" }
const MODELS = [
  { role: "strong", name: "hisar-qwen4-35b-a3b", context: 65536, reasoning: QWEN4 },
  { role: "medium", name: "hisar-qwen2.5-14b", context: 32768 },
]

describe("düşünme seviyesi (RE)", () => {
  it("her seviyenin Türkçe etiketi var (RE-ekler §2)", () => {
    expect(reasoningEffortValues.map((v) => REASONING[v])).toEqual([
      "Kapalı",
      "En az",
      "Düşük",
      "Orta",
      "Yüksek",
      "Çok yüksek",
      "En yüksek",
    ])
  })

  it("yetenek: liste yokken bilinmiyor, yeteneksiz ya da kurumda olmayan rolde null", () => {
    expect(reasoningSpecFor(undefined, "strong")).toBeUndefined()
    expect(reasoningSpecFor(MODELS, "strong")).toEqual(QWEN4)
    expect(reasoningSpecFor(MODELS, "medium")).toBeNull()
    expect(reasoningSpecFor(MODELS, "yok")).toBeNull()
  })

  it("modele giden değer: boş ve listede olmayan gitmez; yetenek bilinmiyorsa dolu değer gider", () => {
    expect(reasoningOf("", QWEN4)).toBeNull()
    expect(reasoningOf("high", QWEN4)).toBe("high")
    expect(reasoningOf("medium", QWEN4)).toBeNull()
    expect(reasoningOf("high", null)).toBeNull()
    expect(reasoningOf("high", undefined)).toBe("high")
    expect(reasoningOf("", undefined)).toBeNull()
  })

  it("model değişince: listedeki seçim kalır; olmayan asistanda öneriye döner, seste boşalır", () => {
    expect(reasoningForModel("low", QWEN4, "saved")).toBe("low")
    expect(reasoningForModel("max", QWEN4, "saved")).toBe("high")
    expect(reasoningForModel("max", QWEN4, "new")).toBe("high")
    expect(reasoningForModel("max", QWEN4, "voice")).toBe("")
    expect(reasoningForModel("low", QWEN4, "voice")).toBe("low")
  })

  it("boş seçim: yeni asistanda öneriyi alır; kayıtlı asistanda ve seste boş kalır (K1)", () => {
    expect(reasoningForModel("", QWEN4, "new")).toBe("high")
    expect(reasoningForModel("", QWEN4, "saved")).toBe("")
    expect(reasoningForModel("", QWEN4, "voice")).toBe("")
  })

  it("yeteneksiz modelde her seçim boşalır", () => {
    for (const mode of ["new", "saved", "voice"] as const) expect(reasoningForModel("high", null, mode)).toBe("")
  })

  it("form alanı: boş ya da küme içi ad; küme dışı ad geçmez", () => {
    expect(reasoningField.safeParse("").success).toBe(true)
    expect(reasoningField.safeParse("xhigh").success).toBe(true)
    expect(reasoningField.safeParse("ultra").success).toBe(false)
    expect(reasoningField.safeParse(null).success).toBe(false)
  })
})
