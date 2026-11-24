import { describe, expect, it } from "vitest"

import { customerLimits, formatLimit, limitLabel } from "./labels"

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

  // DZ4 adım 6d kısıtları ve tarayıcı sonucu (teslim şartı 5)
  it("araç sonucu ve bütçe kısıtlarının panel adı ve birimi var", () => {
    for (const key of [
      "browser_result_chars",
      "document_result_chars",
      "code_output_chars",
      "attachment_tool_reserve_tokens",
      "mcp_schema_budget_pct",
      "search_tools_results",
    ])
      expect(limitLabel(key), key).not.toBe(key)
    expect(limitLabel("search_tools_results")).toBe("Araç aramasının açtığı en çok araç")
    expect(formatLimit("attachment_tool_reserve_tokens", 4000)).toBe("4.000 token")
    expect(formatLimit("document_result_chars", 8000)).toBe("8.000")
  })

  it("arama kipi ön kontrolünün iki kısıtının panel adı ve birimi var (RM)", () => {
    expect(limitLabel("retrieval_router_timeout_s")).toBe("Arama kipi ön kontrolünün üst süresi")
    expect(limitLabel("retrieval_router_history_messages")).toBe("Arama kipi ön kontrolünün gördüğü son ileti")
    expect(formatLimit("retrieval_router_timeout_s", 5)).toBe(formatLimit("tool_call_timeout_s", 5))
    expect(formatLimit("retrieval_router_history_messages", 4)).toBe("4")
  })
})
