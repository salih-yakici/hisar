/** Ses parçası hizadan bağımsız çözülür: tek sayılı bayttan başlayan görünümde de örnekler doğru (eskiden
 * Int16Array hata verip asistanın sesi kesiliyordu). */
import { describe, expect, it } from "vitest"

import { pcmToFloat } from "./pcm"

describe("pcmToFloat", () => {
  const samples = [0, 16384, -16384, -32768]
  const bytes = new Uint8Array(new Int16Array(samples).buffer)

  it("çift konumlu görünüm", () => {
    expect(Array.from(pcmToFloat(bytes))).toEqual([0, 0.5, -0.5, -1])
  })

  it("tek konumlu görünüm (mesajın içinden) ve artık bayt", () => {
    const message = new Uint8Array(bytes.length + 2)
    message.set(bytes, 1)
    const odd = message.subarray(1, 1 + bytes.length + 1)
    expect(odd.byteOffset % 2).toBe(1)
    expect(Array.from(pcmToFloat(odd))).toEqual([0, 0.5, -0.5, -1])
  })
})
