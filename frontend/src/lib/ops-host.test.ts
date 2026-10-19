import { describe, expect, it } from "vitest"

import { isOpsHost } from "./ops-host"

describe("operatör ana makinesi", () => {
  it("üretimde .env'deki OPS_HOST adı (ops. öneki olmadan da)", () => {
    expect(isOpsHost("hisarops.bulutpark.cloud", "hisarops.bulutpark.cloud")).toBe(true)
    expect(isOpsHost("HisarOps.Bulutpark.cloud", "hisarops.bulutpark.cloud")).toBe(true)
    expect(isOpsHost("hisarportal.bulutpark.cloud", "hisarops.bulutpark.cloud")).toBe(false)
    expect(isOpsHost("ops.bulutpark.cloud", "hisarops.bulutpark.cloud")).toBe(false) // yalnızca tanımlı ad
  })

  it("ad verilmezse yerel kural: ops. öneki", () => {
    expect(isOpsHost("ops.localhost", "")).toBe(true)
    expect(isOpsHost("portal.localhost", "")).toBe(false)
  })
})
