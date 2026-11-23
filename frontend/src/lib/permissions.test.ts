import { describe, expect, it } from "vitest"

import { can, hasPerm } from "./permissions"

describe("izin denetimi (can / hasPerm)", () => {
  it("listede olan izin true, olmayan false; liste yoksa false", () => {
    expect(hasPerm(["platform.users.manage"], "platform.users.manage")).toBe(true)
    expect(hasPerm(["platform.users.manage"], "platform.roles.view")).toBe(false)
    expect(hasPerm(undefined, "platform.roles.view")).toBe(false)
    expect(can({ permissions: ["analytics.view"] }, "analytics.view")).toBe(true)
  })

  it("yazım hatalı izin derlemede yakalanır", () => {
    // @ts-expect-error: "platform.user.manage" katalogda yok (Perm)
    expect(hasPerm(["platform.users.manage"], "platform.user.manage")).toBe(false)
  })
})
