/** Ses seviyesi: sessizlik 0, tam ölçek 1, konuşma arada; yumuşatma yükselişte hızlı, düşüşte yavaş. */
import { describe, expect, it } from "vitest"

import { levelOf, smoothLevel } from "./level"

describe("ses seviyesi", () => {
  it("sessizlik 0, tam ölçek 1, orta seviye arada", () => {
    expect(levelOf([])).toBe(0)
    expect(levelOf(new Int16Array(320), 0x8000)).toBe(0)
    expect(levelOf(new Int16Array(320).fill(0x7fff), 0x8000)).toBe(1)
    const speech = levelOf(new Float32Array(512).fill(0.05)) // ≈ -26 dB
    expect(speech).toBeGreaterThan(0.6)
    expect(speech).toBeLessThan(0.75)
    expect(levelOf(new Float32Array(512).fill(0.0005))).toBe(0) // -66 dB: uğultu
  })

  it("yükselişte hızlı, düşüşte yavaş", () => {
    expect(smoothLevel(0, 1)).toBeCloseTo(0.6)
    expect(smoothLevel(1, 0)).toBeCloseTo(0.85)
  })
})
