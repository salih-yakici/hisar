import { describe, expect, it } from "vitest"

import { onboardingSteps, progress } from "./steps"

describe("onboarding ilerlemesi", () => {
  it("1.2: anahtar yoksa ilk adım yapılacak, diğerleri yakında", () => {
    const steps = onboardingSteps({ keyCount: 0 })
    expect(steps.map((s) => s.status)).toEqual(["todo", "soon", "soon"])
    expect(progress(steps)).toEqual({ done: 0, total: 3, complete: false })
  })

  it("anahtar varsa ilk adım tamam", () => {
    expect(onboardingSteps({ keyCount: 2 })[0].status).toBe("done")
  })

  it("arka uçlar gelince üç adım da veriden türetilir", () => {
    const steps = onboardingSteps({ keyCount: 1, collectionCount: 1, assistantCount: 1 })
    expect(progress(steps).complete).toBe(true)
    expect(onboardingSteps({ keyCount: 1, collectionCount: 0, assistantCount: 0 })[1].status).toBe("todo")
  })
})
