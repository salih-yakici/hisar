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

describe("grafik bloğu", () => {
  const chart =
    '```hisar-chart\n{"schema_version":1,"type":"column","title":"Gelir","categories":["Ç1","Ç2"],"series":[{"name":"2026","values":[1,2]}]}\n```'

  it("geçerli blok grafik olur, metin olarak görünmez", () => {
    const blocks = parseAnswer(`Sonuç.\n\n${chart}`)
    expect(blocks.map((b) => b.kind)).toEqual(["paragraph", "chart"])
    const block = blocks[1] as Extract<(typeof blocks)[number], { kind: "chart" }>
    expect(block.spec.title).toBe("Gelir")
  })

  it("bozuk ya da tavanı aşan blok kartsız düşer, cevap durur", () => {
    expect(parseAnswer("Sonuç.\n\n```hisar-chart\n{bozuk\n```").map((b) => b.kind)).toEqual(["paragraph"])
    const tooMany = JSON.stringify({
      schema_version: 1,
      type: "column",
      categories: Array.from({ length: 25 }, (_, i) => `K${i}`),
      series: [{ name: "X", values: Array.from({ length: 25 }, () => 1) }],
    })
    expect(parseAnswer(`Sonuç.\n\n\`\`\`hisar-chart\n${tooMany}\n\`\`\``).map((b) => b.kind)).toEqual(["paragraph"])
  })

  it("akışta yarım ve birden çok grafik bloğu gizlenir", () => {
    expect(withoutSummary('Sonuç. ```hisar-chart\n{"schema_version":1')).toBe("Sonuç. ")
    expect(withoutSummary(`A ${chart} B ${chart} C`)).toBe("A  B  C")
  })
})
