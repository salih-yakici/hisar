import { describe, expect, it } from "vitest"

import { isOpsHost } from "./ops-host"

describe("operatör ana makinesi", () => {
  it("üretimde .env'deki OPS_HOST adı (ops. öneki olmadan da)", () => {
    expect(isOpsHost("hisarops.bulutpark.com", "hisarops.bulutpark.com")).toBe(true)
    expect(isOpsHost("HisarOps.Bulutpark.com", "hisarops.bulutpark.com")).toBe(true)
    expect(isOpsHost("hisarportal.bulutpark.com", "hisarops.bulutpark.com")).toBe(false)
    expect(isOpsHost("ops.bulutpark.com", "hisarops.bulutpark.com")).toBe(false) // yalnızca tanımlı ad
  })

  it("ad verilmezse yerel kural: ops. öneki", () => {
    expect(isOpsHost("ops.localhost", "")).toBe(true)
    expect(isOpsHost("portal.localhost", "")).toBe(false)
  })
})
