import { readFileSync } from "node:fs"
import { join } from "node:path"
import { describe, expect, it } from "vitest"

import { parseChartSpec } from "@/lib/charts/chart-spec"
import { formatChartValue } from "@/lib/format"
import { setLanguage } from "@/lib/i18n"

const DOCGEN = join(import.meta.dirname, "../../../../backend")

/** Tavanlar sözleşme dosyasından okunur (`CHART_*_MAX`): iki taraf ayrışırsa test kırmızı. */
const CONTRACT = readFileSync(join(DOCGEN, "modules/docgen/contract/chart.py"), "utf8")
const limit = (name: string) => {
  const m = new RegExp(`^CHART_${name}_MAX = (\\d+)`, "m").exec(CONTRACT)
  if (!m) throw new Error(`sözleşmede CHART_${name}_MAX yok`)
  return Number(m[1])
}
const CHART_LIMITS = {
  categories: limit("CATEGORIES"),
  series: limit("SERIES"),
  points: limit("POINTS"),
  text: limit("TEXT"),
  title: limit("TITLE"),
}

/** Ortak örnek kümesi: sunum (docgen) ile aynı dosya, aynı sonuç (SM, security koşul 10). */
interface Sample {
  name: string
  spec: unknown
}
const SAMPLES: { valid: Sample[]; invalid: Sample[] } = JSON.parse(
  readFileSync(join(DOCGEN, "tests/modules/docgen/chart_samples.json"), "utf8")
)
const parse = (spec: unknown) => parseChartSpec(JSON.stringify(spec))
const column = (categories: string[], series: { name: string; values: number[] }[], extra: object = {}) => ({
  schema_version: 1,
  type: "column",
  categories,
  series,
  ...extra,
})
const names = (n: number, prefix = "K") => Array.from({ length: n }, (_, i) => `${prefix}${i}`)

describe("hisar-chart şeması: ortak örnek kümesi", () => {
  it.each(SAMPLES.valid.map((s) => [s.name, s.spec]))("geçerli: %s", (_, spec) => {
    expect(parse(spec)).not.toBeNull()
  })

  it.each(SAMPLES.invalid.map((s) => [s.name, s.spec]))("geçersiz: %s", (_, spec) => {
    expect(parse(spec)).toBeNull()
  })
})

describe("hisar-chart şeması: tavanlar sözleşmeyle aynı", () => {
  const one = (n: number) => [{ name: "X", values: Array.from({ length: n }, () => 1) }]

  it("kategori sayısı", () => {
    expect(parse(column(names(CHART_LIMITS.categories), one(CHART_LIMITS.categories)))).not.toBeNull()
    expect(parse(column(names(CHART_LIMITS.categories + 1), one(CHART_LIMITS.categories + 1)))).toBeNull()
  })

  it("seri sayısı", () => {
    const series = (n: number) => names(n, "S").map((name) => ({ name, values: [1] }))
    expect(parse(column(["A"], series(CHART_LIMITS.series)))).not.toBeNull()
    expect(parse(column(["A"], series(CHART_LIMITS.series + 1)))).toBeNull()
  })

  it("dağılımda nokta sayısı", () => {
    const scatter = (n: number) => ({
      schema_version: 1,
      type: "scatter",
      series: [{ name: "X", points: Array.from({ length: n }, (_, i) => ({ x: i, y: i })) }],
    })
    expect(parse(scatter(CHART_LIMITS.points))).not.toBeNull()
    expect(parse(scatter(CHART_LIMITS.points + 1))).toBeNull()
  })

  it("metin ve başlık uzunluğu (kod noktası sayılır)", () => {
    const text = (n: number) => "ş".repeat(n)
    expect(parse(column([text(CHART_LIMITS.text)], one(1)))).not.toBeNull()
    expect(parse(column([text(CHART_LIMITS.text + 1)], one(1)))).toBeNull()
    expect(parse(column(["A"], one(1), { unit: text(CHART_LIMITS.text + 1) }))).toBeNull()
    expect(parse(column(["A"], one(1), { title: text(CHART_LIMITS.title) }))).not.toBeNull()
    expect(parse(column(["A"], one(1), { title: text(CHART_LIMITS.title + 1) }))).toBeNull()
  })

  it("renk, URL ve HTML alanı okunmaz; bozuk JSON düşer", () => {
    const spec = parse(column(["A"], one(1), { color: "red", url: "https://x", html: "<b>x</b>" }))
    expect(spec).not.toBeNull()
    expect(Object.keys(spec ?? {})).not.toEqual(expect.arrayContaining(["color", "url", "html"]))
    expect(parseChartSpec("{bozuk")).toBeNull()
    expect(parseChartSpec("[]")).toBeNull()
  })
})

/** Hücre başlangıç kümeleri `domain/text.py`'den okunur (`FORMULA_LEADS`, `LINK_LEADS`): ön yüz her birini reddeder. */
const TEXT_RULES = readFileSync(join(DOCGEN, "modules/docgen/domain/text.py"), "utf8")
const leads = (name: string): string[] => {
  const m = new RegExp(`^${name} = \\((.*)\\)$`, "m").exec(TEXT_RULES)
  if (!m) throw new Error(`text.py'de ${name} yok`)
  return (m[1].match(/"(?:[^"\\]|\\.)*"/g) ?? []).map((q): string => JSON.parse(q))
}

describe("hisar-chart şeması: hesap tablosu başlangıçları docgen ile aynı (security YÜKSEK 2 / ORTA 3)", () => {
  const placements = (text: string) => [
    column(["Ç1", text], [{ name: "X", values: [1, 2] }]),
    column(["Ç1"], [{ name: text, values: [1] }]),
    column(["Ç1"], [{ name: "X", values: [1] }], { title: text }),
    column(["Ç1"], [{ name: "X", values: [1] }], { unit: text }),
  ]

  it.each([...leads("FORMULA_LEADS"), ...leads("LINK_LEADS")].map((l) => [JSON.stringify(l), l]))(
    "docgen kümesi reddedilir: %s",
    (_, lead) => {
      for (const spec of placements(`${lead}kotu`)) expect(parse(spec)).toBeNull()
    }
  )

  it.each([
    "{=1+1}",
    "{=SUM(A1:A2)}",
    "http://kotu.test/x",
    "https://kotu.test/x",
    "ftp://kotu.test/x",
    "ftps://kotu.test/x",
    "mailto:a@kotu.test",
    "internal:Sheet1!A1",
    "external:c:\\x.xlsx",
    "file://kotu.test/pay/a",
    "HTTP://kotu.test/x",
    "File://kotu.test/a",
  ])("dizi formülü ve bağlantı başlangıcı reddedilir: %s", (text) => {
    for (const spec of placements(text)) expect(parse(spec)).toBeNull()
  })

  it("metnin içindeki bağlantı ve süslü ayraç geçer", () => {
    expect(
      parse(column(["Bkz. http://ornek.test", "Ç2"], [{ name: "X", values: [1, 2] }], { title: "Gelir {=}" }))
    ).not.toBeNull()
  })
})

describe("grafik sayı biçimi", () => {
  it("değer kümesi sabit tablodan Intl'e eşlenir", () => {
    setLanguage("tr")
    expect(formatChartValue(1234.5, "integer")).toBe("1.235")
    expect(formatChartValue(12.5, "decimal")).toBe("12,50")
    expect(formatChartValue(0.45, "percent")).toBe("%45")
    expect(formatChartValue(1234.5, "currency_try")).toMatch(/1\.234,50/)
  })
})
