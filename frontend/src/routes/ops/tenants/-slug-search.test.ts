import { describe, expect, it } from "vitest"

import { tenantSearchSchema } from "./-tenant-search"

describe("operatör kurum sayfası sekmesi", () => {
  it("eski Türkçe değer (?tab=ozet) varsayılan sekmeye düşer; İngilizce değer kalır", () => {
    expect(tenantSearchSchema.parse({ tab: "ozet" })).toEqual({ tab: undefined })
    expect(tenantSearchSchema.parse({ tab: "billing" })).toEqual({ tab: "billing" })
  })
})
