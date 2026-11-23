import { describe, expect, it } from "vitest"

import { capacityTone, errorRateTone, satisfactionTone } from "./health-thresholds"

describe("sağlık eşikleri (K2)", () => {
  it("hata oranı sınırda: tam 0,05 iyi, üstü uyarı; 0,15 üstü kötü", () => {
    expect(errorRateTone(0.05)).toBe("good")
    expect(errorRateTone(0.051)).toBe("warn")
    expect(errorRateTone(0.15)).toBe("warn")
    expect(errorRateTone(0.151)).toBe("bad")
  })

  it("memnuniyet sınırda: tam 0,8 iyi, tam 0,6 uyarı", () => {
    expect(satisfactionTone(0.8)).toBe("good")
    expect(satisfactionTone(0.6)).toBe("warn")
    expect(satisfactionTone(0.59)).toBe("bad")
  })

  it("kapasite: 0,7 uyarı, 0,9 kritik", () => {
    expect(capacityTone(0.69)).toBe("good")
    expect(capacityTone(0.7)).toBe("warn")
    expect(capacityTone(0.9)).toBe("bad")
  })
})
