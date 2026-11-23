import { describe, expect, it } from "vitest"

import { customerLimits, formatLimit } from "./labels"

describe("kısıt etiketi ve biçimi", () => {
  it("birimler seçili dilde; 0 sınırsız; bayt formatBytes", () => {
    expect(formatLimit("request_output_tokens", 100000)).toBe("100.000 token")
    expect(formatLimit("document_max_bytes", 52428800)).toBe("50 MB")
    expect(formatLimit("search_per_minute", 30)).toBe("30 / dakika")
    expect(formatLimit("users_per_tenant", 0)).toBe("sınırsız")
    expect(formatLimit("bilinmeyen", 7)).toBe("7")
  })

  it("müşteriye platform iç kısıtları gösterilmez, bilinmeyen anahtar atlanır", () => {
    const rows = customerLimits({
      request_output_tokens: 8000,
      login_per_minute_per_ip: 10,
      embed_batch_size: 32,
      yeni: 1,
    })
    expect(rows.map((r) => r.key)).toEqual(["request_output_tokens"])
  })
})
