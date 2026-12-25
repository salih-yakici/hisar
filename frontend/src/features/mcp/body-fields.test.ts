import { describe, expect, it } from "vitest"

import { bodyFields, parseBody, withFieldEdits, type JsonSchema } from "./body-fields"

/** Metnin şeması; okunamadıysa test düşer. */
function schemaOf(value: unknown): JsonSchema {
  const body = parseBody(typeof value === "string" ? value : JSON.stringify(value))
  if (body.kind !== "example" && body.kind !== "schema") throw new Error(JSON.stringify(body))
  return body.schema
}
const rows = (schema: JsonSchema) =>
  bodyFields(schema).map((f) => [f.path, f.type, f.items, f.required ? "zorunlu" : "isteğe bağlı"])

describe("JSON örneği → gövde şeması", () => {
  it("iç içe nesne ve nesne listesi; değerler şemaya girmez", () => {
    const schema = schemaOf({
      depo: "Ankara",
      satirlar: [{ urun_kodu: "TR-1042", miktar: 5 }],
      teslim: { tarih: "2026-12-28", acil: false, oran: 0.5 },
    })
    expect(schema).toEqual({
      type: "object",
      properties: {
        depo: { type: "string" },
        satirlar: {
          type: "array",
          items: {
            type: "object",
            properties: { urun_kodu: { type: "string" }, miktar: { type: "integer" } },
            required: ["urun_kodu", "miktar"],
          },
        },
        teslim: {
          type: "object",
          properties: { tarih: { type: "string" }, acil: { type: "boolean" }, oran: { type: "number" } },
          required: ["tarih", "acil", "oran"],
        },
      },
      required: ["depo", "satirlar", "teslim"],
    })
    expect(JSON.stringify(schema)).not.toMatch(/Ankara|TR-1042|2026/)
  })

  it("nesne listesi bütün öğelerden: her öğede olmayan alan zorunlu değil, tam ve kesirli sayı sayı olur", () => {
    const schema = schemaOf({ satirlar: [{ kod: "a", miktar: 1 }, { kod: "b", miktar: 1.5, not: "acil" }, null] })
    expect(rows(schema)).toEqual([
      ["satirlar", "array", "object", "zorunlu"],
      ["satirlar[].kod", "string", null, "zorunlu"],
      ["satirlar[].miktar", "number", null, "zorunlu"],
      ["satirlar[].not", "string", null, "isteğe bağlı"],
    ])
  })

  it("null, boş liste ve türü değişen alan zorunlu başlamaz (A-K4)", () => {
    const schema = schemaOf({ ad: "x", bos: null, etiketler: [], karisik: [1, "a"], ust: [{ v: 1 }, { v: "a" }] })
    expect(schema.required).toEqual(["ad", "karisik", "ust"])
    expect(rows(schema)).toEqual([
      ["ad", "string", null, "zorunlu"],
      ["bos", "any", null, "isteğe bağlı"],
      ["etiketler", "array", "any", "isteğe bağlı"],
      ["karisik", "array", "any", "zorunlu"],
      ["ust", "array", "object", "zorunlu"],
      ["ust[].v", "any", null, "isteğe bağlı"],
    ])
  })

  it("bir öğede null olan alanın türü ötekilerden, ama zorunlu değil", () => {
    expect(rows(schemaOf([{ not: null }, { not: "a" }]))).toEqual([["not", "string", null, "isteğe bağlı"]])
  })

  it("kök liste: alanlar öğenin alanları", () => {
    const schema = schemaOf([{ id: 1 }])
    expect(schema.type).toBe("array")
    expect(rows(schema)).toEqual([["id", "integer", null, "zorunlu"]])
  })

  it("adı example, type ya da __proto__ olan alan kaybolmaz ve şema sanılmaz", () => {
    const schema = schemaOf('{"example": "a", "type": "object", "default": 1, "__proto__": "b"}')
    expect(rows(schema).map(([path]) => path)).toEqual(["example", "type", "default", "__proto__"])
    expect(parseBody('{"type": "object", "properties": {"renk": "mavi"}}').kind).toBe("example")
  })
})

describe("yapıştırılan JSON Şeması", () => {
  const PASTED = {
    $schema: "https://json-schema.org/draft/2020-12/schema",
    type: "object",
    example: { tur: "gizli" },
    properties: {
      tur: { type: "string", enum: ["ariza", "talep"], default: "gizli", description: "Kaydın türü" },
      example: { type: ["string", "null"], examples: ["gizli"] },
      kisi: { type: "object", properties: { ad: { type: "string", example: "gizli" } }, required: ["ad"] },
    },
    required: ["tur"],
  }

  it("örnekler her derinlikte atılır; example adlı alan, enum, açıklama ve zorunluluk kalır", () => {
    const body = parseBody(JSON.stringify(PASTED))
    expect(body.kind).toBe("schema")
    const schema = schemaOf(PASTED)
    expect(JSON.stringify(schema)).not.toMatch(/gizli|\$schema/)
    expect(bodyFields(schema)).toMatchObject([
      { name: "tur", options: ["ariza", "talep"], required: true, description: "Kaydın türü" },
      { name: "example", type: "string", required: false },
      { name: "kisi", type: "object", required: false },
      { name: "ad", path: "kisi.ad", depth: 1, required: true },
    ])
  })

  it("$ref kabul edilmez; $ref adlı alan sorun değil", () => {
    const withRef = { type: "object", properties: { a: { $ref: "#/$defs/A" } }, $defs: { A: { type: "string" } } }
    expect(parseBody(JSON.stringify(withRef))).toEqual({ kind: "issue", issue: "unsupported_ref" })
    expect(schemaOf({ type: "object", properties: { $ref: { type: "string" } } })).toBeTruthy()
  })

  it.each([[{ a: null, b: [], c: { d: [{ e: 1 }] } }], [[]], [{}], [[[1]]]])(
    "örnekten çıkan şema metin olarak geri okununca aynı kalır: %j",
    (example) => {
      const schema = schemaOf(example)
      expect(parseBody(JSON.stringify(schema))).toEqual({ kind: "schema", schema })
    }
  )
})

describe("okunamayan metin", () => {
  it.each([
    ["{ bozuk", "invalid_json"],
    ['"metin"', "not_container"],
    ["null", "not_container"],
    ["[".repeat(5000) + "]".repeat(5000), "too_deep"],
  ])("%.12s → %s", (text, issue) => {
    expect(parseBody(text)).toEqual({ kind: "issue", issue })
  })

  it("boş metin gövdesizdir", () => expect(parseBody("  \n")).toEqual({ kind: "empty" }))
})

describe("alan düzenlemeleri", () => {
  const schema = schemaOf({ "a.b": "x", satirlar: [{ miktar: 1, "x/y": 2 }] })
  const pointer = (path: string) => bodyFields(schema).find((f) => f.path === path)?.pointer ?? ""

  it("satırlar düzenlenmiş şemadan okunur; asıl şema değişmez", () => {
    const before = structuredClone(schema)
    const edited = withFieldEdits(schema, {
      [pointer("a.b")]: { required: false, description: "  Depo adı " },
      [pointer("satirlar[].miktar")]: { description: "Çıkış için eksi" },
      [pointer("satirlar[].x/y")]: { required: false },
    })
    expect(edited).toEqual({
      type: "object",
      properties: {
        "a.b": { type: "string", description: "Depo adı" },
        satirlar: {
          type: "array",
          items: {
            type: "object",
            properties: { miktar: { type: "integer", description: "Çıkış için eksi" }, "x/y": { type: "integer" } },
            required: ["miktar"],
          },
        },
      },
      required: ["satirlar"],
    })
    expect(schema).toEqual(before)
  })

  it("son zorunlu kalkınca liste kalkar, yeniden açılınca döner; boş açıklama silinir; kalkan alan atlanır", () => {
    const one = schemaOf({ a: "x" })
    const off = withFieldEdits(one, { "/properties/a": { required: false, description: "d" }, "/properties/yok": {} })
    expect(off).toEqual({ type: "object", properties: { a: { type: "string", description: "d" } } })
    expect(withFieldEdits(off, { "/properties/a": { required: true, description: " " } })).toEqual(one)
  })
})
