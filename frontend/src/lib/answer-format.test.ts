import { describe, expect, it } from "vitest"

import { citedNumbers, parseAnswer, parseNextSteps, parseSummary, withoutSummary } from "./answer-format"

describe("cevap biçimi", () => {
  it("atıf ve kalın metni ayırır, HTML'i metin olarak bırakır", () => {
    expect(parseAnswer("**On dört** gün [1][2] <b>x</b>")).toEqual([
      {
        kind: "paragraph",
        parts: [
          { kind: "bold", text: "On dört" },
          { kind: "text", text: " gün " },
          { kind: "cite", n: 1 },
          { kind: "cite", n: 2 },
          { kind: "text", text: " <b>x</b>" },
        ],
      },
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

describe("zengin cevap", () => {
  it("başlık, tablo ve kod bloğunu ayırır", () => {
    const blocks = parseAnswer(
      "## Tablo\n| Cihaz | Sınıf |\n|---|---|\n| ANK | AÇIK RİSK [1] |\n\n```\nset status disable\n```"
    )
    expect(blocks.map((b) => b.kind)).toEqual(["heading", "table", "code"])
    const table = blocks[1] as Extract<(typeof blocks)[number], { kind: "table" }>
    expect(table.rows[0][1]).toEqual([
      { kind: "text", text: "AÇIK RİSK " },
      { kind: "cite", n: 1 },
    ])
  })

  it("boru içeren düz cümle tablo sayılmaz", () => {
    expect(parseAnswer("a | b demek").map((b) => b.kind)).toEqual(["paragraph"])
  })

  it("özet bloğu metinden düşer, kart olarak okunur", () => {
    const text =
      'Sonuç.\n\n```hisar-summary\n{"cards":[{"label":"Açık","value":3,"tone":"danger"},{"label":"X","value":1,"tone":"pembe"}]}\n```'
    expect(parseAnswer(text).map((b) => b.kind)).toEqual(["paragraph"])
    expect(parseSummary(text)).toEqual([
      { label: "Açık", value: 3, tone: "danger" },
      { label: "X", value: 1, tone: "neutral" },
    ])
    expect(withoutSummary("Sonuç. ```hisar-summary\n{yarım")).toBe("Sonuç. ")
  })

  it("bozuk özet bloğunda kart yok, cevap durur", () => {
    expect(parseSummary("```hisar-summary\n{bozuk\n```")).toBeNull()
    expect(parseSummary("düz metin")).toBeNull()
  })
})

describe("sonraki adımlar", () => {
  const block = '```hisar-next\n{"next":["PDF üret","PDF üret",7,"Jira kaydı aç","Duyuru yaz","Fazla"]}\n```'

  it("metinden düşer, en çok üç benzersiz metin okunur", () => {
    expect(parseAnswer(`Sonuç.\n\n${block}`).map((b) => b.kind)).toEqual(["paragraph"])
    expect(parseNextSteps(block)).toEqual(["PDF üret", "Jira kaydı aç", "Duyuru yaz"])
    expect(withoutSummary("Sonuç. ```hisar-next\n{yarım")).toBe("Sonuç. ")
  })

  it("bozuk blokta öneri yok", () => {
    expect(parseNextSteps("```hisar-next\n{bozuk\n```")).toEqual([])
    expect(parseNextSteps("düz metin")).toEqual([])
  })
})
