import { describe, expect, it } from "vitest"

import { citedNumbers, parseAnswer, parseInline } from "./answer-format"

describe("cevap biçimi", () => {
  it("atıf ve kalın metni ayırır, HTML'i metin olarak bırakır", () => {
    expect(parseInline("**On dört** gün [1][2] <b>x</b>")).toEqual([
      { kind: "bold", text: "On dört" },
      { kind: "text", text: " gün " },
      { kind: "cite", n: 1 },
      { kind: "cite", n: 2 },
      { kind: "text", text: " <b>x</b>" },
    ])
  })

  it("madde listesini ve paragrafları ayırır", () => {
    const blocks = parseAnswer("Süreler:\n\n- 1-5 yıl: 14 gün [1]\n- 5-15 yıl: 20 gün\n\nSon.")
    expect(blocks.map((b) => b.kind)).toEqual(["paragraph", "list", "paragraph"])
  })

  it("atıf numaralarını toplar", () => {
    expect([...citedNumbers("a [2] b [1][2]")].sort()).toEqual([1, 2])
  })
})
