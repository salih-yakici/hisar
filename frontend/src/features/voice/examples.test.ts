import { describe, expect, it } from "vitest"

import { speechExamples, transcriptionExamples } from "./examples"

const base = "https://api.ornek.com/v1"

describe("speechExamples", () => {
  it("varsayılan ayarlar yazılmaz, değişenler örneğe girer; anahtar yer tutucu", () => {
    const plain = speechExamples(base, { input: "Merhaba", voice: "varsayilan", speed: 1, normalize: true })
    expect(plain.curl).toContain(`"voice": "varsayilan"`)
    expect(plain.curl).not.toContain("speed")
    expect(plain.curl).toContain("$HISAR_API_KEY")
    const tuned = speechExamples(base, { input: "O'nun", voice: "varsayilan", speed: 1.2, normalize: false })
    expect(tuned.curl).toContain(`"speed": 1.2`)
    expect(tuned.curl).toContain(`'\\''`) // kesme işareti kabukta güvenli
    expect(tuned.python).toContain(`extra_body={"normalize": False}`)
  })
})

describe("transcriptionExamples", () => {
  it("dil ve ipucu verildiyse eklenir", () => {
    const ex = transcriptionExamples(base, "tr", "KVKK, SGK")
    expect(ex.curl).toContain("-F language=tr")
    expect(ex.python).toContain(`prompt="KVKK, SGK"`)
    expect(transcriptionExamples(base, "", "").curl).toContain("-F file=@kayit.wav")
  })
})
