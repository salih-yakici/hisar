import { describe, expect, it } from "vitest"

import { encodeWav } from "./wav"

describe("encodeWav", () => {
  it("16 bit tek kanal PCM başlığı ve kırpılmış örnekler", () => {
    const view = new DataView(encodeWav(new Float32Array([0, 1, -1, 2]), 16_000))
    const text = (o: number) => String.fromCharCode(...Array.from({ length: 4 }, (_, i) => view.getUint8(o + i)))
    expect([text(0), text(8), text(36)]).toEqual(["RIFF", "WAVE", "data"])
    expect(view.getUint16(22, true)).toBe(1) // tek kanal
    expect(view.getUint32(24, true)).toBe(16_000)
    expect(view.getUint32(40, true)).toBe(8) // 4 örnek × 2 bayt
    expect([0, 1, 2, 3].map((i) => view.getInt16(44 + i * 2, true))).toEqual([0, 32767, -32768, 32767])
  })
})
