import { describe, expect, it } from "vitest"

import { formatLimit, visibleLimits } from "./limits"

describe("kısıt gösterimi", () => {
  it("birimler Türkçe ve tr-TR biçimli", () => {
    expect(formatLimit(100000, "tokens")).toBe("100.000\u00a0token")
    expect(formatLimit(52428800, "bytes")).toBe("50\u00a0MB")
    expect(formatLimit(30, "per_minute")).toBe("30\u00a0/\u00a0dakika")
  })

  it("platform iç kısıtları gösterilmez, bilinmeyen anahtar atlanır", () => {
    const rows = visibleLimits({
      request_output_tokens: 8000,
      login_per_minute_per_ip: 10,
      embed_batch_size: 32,
      yeni: 1,
    })
    expect(rows.map((r) => r.key)).toEqual(["request_output_tokens"])
  })
})
