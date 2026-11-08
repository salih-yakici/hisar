import { describe, expect, it } from "vitest"

import { consentUrl } from "./api"
import { toVoiceBody, voiceProfileSchema } from "./schemas"
import { judgeLevel, measure } from "./wav"

describe("ses kütüphanesi (S4a)", () => {
  it("rıza bağlantısının sırrı adresin # kısmında (sunucuya gitmez)", () => {
    expect(consentUrl("abc_-1", "https://portal.example")).toBe("https://portal.example/voice-consent#abc_-1")
  })

  it("form gövdesi backend ile hizalı; sınırlar doğrulanır", () => {
    const ok = voiceProfileSchema.safeParse({ name: " Duyuru ", ownerName: " Ayşe ", description: "", allowedKeys: [] })
    expect(ok.success).toBe(true)
    expect(toVoiceBody({ name: " Duyuru ", ownerName: " Ayşe ", description: " IVR ", allowedKeys: ["ivr"] })).toEqual({
      name: "Duyuru",
      owner_name: "Ayşe",
      description: "IVR",
      allowed_keys: ["ivr"],
    })
    const bad = voiceProfileSchema.safeParse({
      name: "",
      ownerName: "x".repeat(81),
      description: "",
      allowedKeys: Array.from({ length: 21 }, (_, i) => `k${i}`),
    })
    expect(bad.success ? [] : bad.error.issues.map((i) => i.path[0])).toEqual(["name", "ownerName", "allowedKeys"])
  })

  it("örnek kaydın seviyesi: sessiz, kırpılmış, iyi", () => {
    const quiet = measure(new Float32Array(16000).fill(0.001), 16000)
    expect(quiet.seconds).toBe(1)
    expect(judgeLevel(quiet)).toBe("quiet")
    expect(judgeLevel(measure(new Float32Array([0.2, -1, 0.3]), 16000))).toBe("clipped")
    expect(judgeLevel(measure(new Float32Array([0.2, -0.3, 0.25]), 16000))).toBe("good")
  })
})
