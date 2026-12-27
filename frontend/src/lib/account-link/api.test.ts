import { afterEach, describe, expect, it } from "vitest"

import { currentPath } from "./api"

describe("hesap bağlama dönüşü", () => {
  afterEach(() => window.history.replaceState(null, "", "/"))

  it("currentPath dönüş sorgusundaki account ve code'u siler, diğerlerini korur", () => {
    window.history.replaceState(null, "", "/tools?tab=connections&account=error&code=denied")
    expect(currentPath()).toBe("/tools?tab=connections")
  })
})
