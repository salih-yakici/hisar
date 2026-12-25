import { describe, expect, it } from "vitest"

import { bodyFields } from "./body-fields"
import { parseCurl } from "./curl-import"
import {
  bodySchema,
  changesMeaning,
  exampleValue,
  expectedName,
  flatFields,
  formOfCurl,
  missingPathParams,
  operationBody,
  operationForm,
  switchedBody,
} from "./operation-draft"
import { operationSchemaFor } from "./schemas"
import type { ApiOperation } from "./types"

const DESCRIPTION = "Verilen ürün kodunun depolardaki güncel stok miktarını döner."
const READ: ApiOperation = {
  name: "urun_stogu",
  method: "get",
  path: "/stok/{urun_kodu}",
  description: DESCRIPTION,
  kind: "read",
  params: ["urun_kodu", "filter[depo]", "etiket"],
  has_body: false,
  parameters: [
    { name: "urun_kodu", location: "path", type: "string", required: true, description: "Ürün kodu", example: "TR-1" },
    { name: "filter[depo]", location: "query", type: null, required: false, description: "", example: 7 },
    {
      name: "etiket",
      location: "query",
      type: "array",
      items: "integer",
      required: false,
      description: "",
      example: 3,
    },
  ],
  body_schema: null,
  body_required: false,
}
const WRITE: ApiOperation = {
  ...READ,
  name: "talep_ac",
  method: "post",
  path: "/talepler",
  kind: "write",
  parameters: [],
  body_schema: { type: "object", title: "Talep", properties: { konu: { type: "string", example: "x" } } },
  body_required: false,
}
const messages = (form: ReturnType<typeof operationForm>, op: ApiOperation | null = null) => {
  const parsed = operationSchemaFor(op).safeParse(form)
  return parsed.success ? {} : Object.fromEntries(parsed.error.issues.map((i) => [i.path.join("."), i.message]))
}

describe("kayıtlı uç → form → istek", () => {
  it("dokunulmayan uç aynen geri gider: gösterilemeyen şema null, örnek türüyle, gövde birebir", () => {
    expect(messages(operationForm(READ), READ)).toEqual({})
    const read = operationBody(operationForm(READ), READ)
    expect(read.params).toEqual([
      expect.objectContaining({ name: "urun_kodu", in: "path", type: "string", example: "TR-1" }),
      expect.objectContaining({ name: "filter[depo]", in: "query", type: null, items: null, example: 7 }),
      expect.objectContaining({ name: "etiket", type: "array", items: "integer", example: 3 }),
    ])
    expect(changesMeaning(READ, read)).toBe(false)

    const write = operationBody(operationForm(WRITE), WRITE)
    expect(write.body).toEqual(WRITE.body_schema)
    expect(write.body_required).toBe(false)
    expect(changesMeaning(WRITE, write)).toBe(false)
  })

  it("yazarken yoldan bir an çıkan parametre bilgisini kaybetmez; gönderimde yalnız yoldakiler", () => {
    const form = operationForm(READ)
    const typing = { ...form, path: "/stok/{urun_kodu" }
    expect(operationBody(typing, READ).params?.map((p) => p.name)).toEqual(["filter[depo]", "etiket"])
    expect(missingPathParams("/stok/{urun_kodu}", form.params)).toEqual([])
    expect(missingPathParams("/stok/{urun_kodu}/{depo}", form.params)).toEqual([
      expect.objectContaining({ name: "depo", in: "path", required: true }),
    ])
  })

  it("GET'e çevrilen uçta gövde gitmez; belgeden gövdeli gelen GET'in gövdesi kalır", () => {
    expect(operationBody({ ...operationForm(WRITE), method: "get" }, WRITE).body).toBeNull()
    const search: ApiOperation = { ...WRITE, method: "get", kind: "read" }
    expect(operationBody(operationForm(search), search).body).toEqual(WRITE.body_schema)
  })
})

describe("anlam değişimi", () => {
  const form = operationForm(WRITE)
  const change = (patch: Partial<typeof form>) => changesMeaning(WRITE, operationBody({ ...form, ...patch }, WRITE))

  it("yöntem, yol, sınıf, yazan uçta parametre ve gövde değiştirir; açıklama ve örnek değiştirmez", () => {
    expect(change({ method: "put" })).toBe(true)
    expect(change({ path: "/talep" })).toBe(true)
    expect(change({ kind: "destructive" })).toBe(true)
    expect(change({ body_required: true })).toBe(true)
    expect(change({ body_text: "" })).toBe(true)
    expect(change({ body_edits: { "/properties/konu": { required: true } } })).toBe(true)
    expect(change({ body_edits: { "/properties/konu": { required: false } } })).toBe(false)
    expect(change({ description: `${DESCRIPTION} Yeni.` })).toBe(false)
  })

  it("okuma ucunda parametre değişimi adı korur", () => {
    const read = operationForm(READ)
    expect(changesMeaning(READ, operationBody({ ...read, params: read.params.slice(0, 1) }, READ))).toBe(false)
  })
})

describe("gövde", () => {
  it("gönderilen şemanın satırları ekrandakiyle aynı; örnek değer şemaya girmez (A-T6, A-K4)", () => {
    const form = {
      ...operationForm(null),
      method: "post" as const,
      body_text: '{"konu":"Gizli arıza","ek":null,"satirlar":[{"kod":"A1"},{"kod":"B2","adet":4}]}',
      body_edits: { "/properties/konu": { description: "Talebin konusu" } },
    }
    const body = operationBody(form, null).body ?? {}
    expect(bodyFields(body)).toEqual(bodyFields(bodySchema(form, null) ?? {}))
    expect(bodyFields(body).map((f) => [f.path, f.type, f.required])).toEqual([
      ["konu", "string", true],
      ["ek", "any", false],
      ["satirlar", "array", true],
      ["satirlar[].kod", "string", true],
      ["satirlar[].adet", "integer", false],
    ])
    expect(JSON.stringify(body)).not.toMatch(/Gizli|A1|B2/)
  })

  it("düz gövde JSON ile alan alan arasında kayıpsız geçer; iç içe ya da okunamayan geçmez", () => {
    const form = { ...operationForm(null), method: "post" as const, body_text: '{"konu":"x","etiketler":["y"]}' }
    const rows = switchedBody(form, null)
    expect(rows?.body_fields).toEqual([
      { name: "konu", type: "string", required: true, description: "" },
      { name: "etiketler", type: "array:string", required: true, description: "" },
    ])
    const fields = { ...form, ...rows }
    expect(bodySchema(fields, null)).toEqual(bodySchema(form, null))
    expect(bodySchema({ ...fields, ...switchedBody(fields, null) }, null)).toEqual(bodySchema(form, null))
    expect(switchedBody({ ...form, body_text: '{"a":{"b":1}}' }, null)).toBeNull()
    expect(switchedBody({ ...form, body_text: "{" }, null)).toBeNull()
    expect(flatFields({ type: "object", properties: { durum: { type: "string", enum: ["a"] } } })).toBeNull()
  })
})

describe("doğrulama", () => {
  const ok = { ...operationForm(null), path: "/stok", description: DESCRIPTION }

  it("geçerli form geçer; yol, açıklama ve parametre kuralları alanın altında", () => {
    expect(messages(ok)).toEqual({})
    expect(messages({ ...ok, path: "stok?a=1" })).toHaveProperty("path")
    expect(messages({ ...ok, path: "/a/../b" }).path).toBe("Yolda . ya da .. parçası olamaz.")
    expect(messages({ ...ok, path: "/{ürün}", params: missingPathParams("/{ürün}", []) })).toHaveProperty("path")
    expect(messages({ ...ok, description: `kısa${" ".repeat(60)}açıklama` })).toEqual({
      description: "En az 40 karakter yaz.",
    })
    const depo = { name: "depo", in: "query" as const, type: "integer" as const, required: false, description: "" }
    expect(
      messages({
        ...ok,
        params: [
          { ...depo, example: "" },
          { ...depo, example: "bir" },
        ],
      })
    ).toEqual({
      "params.0.name": "Bu ad iki kez geçiyor.",
      "params.1.name": "Bu ad iki kez geçiyor.",
      "params.1.example": "Örnek değer seçilen türde olmalı.",
    })
  })

  it("bozuk gövde yalnız gövde alan yöntemde engeller", () => {
    expect(messages({ ...ok, method: "post", body_text: "{" })).toHaveProperty("body_text")
    expect(messages({ ...ok, body_text: "{" })).toEqual({})
  })

  it("örnek değer türüne çevrilir; uymayan reddedilir", () => {
    expect(exampleValue(" 12 ", "integer")).toBe(12)
    expect(exampleValue("1.5", "array:number")).toBe(1.5)
    expect(exampleValue("true", "boolean")).toBe(true)
    expect(exampleValue("0012", "string")).toBe("0012")
    expect(exampleValue("", "integer")).toBeNull()
    expect(exampleValue("1.5", "integer")).toBeUndefined()
  })
})

describe("cURL ve ad", () => {
  it("taslak formu doldurur; değerler yok, açıklama kalır", () => {
    const parsed = parseCurl(
      `curl -X POST 'https://api.example.test/v1/talepler/{id}?acil=true&etiket=1&etiket=2' -H 'Authorization: Bearer GIZLI' -d '{"konu":"GIZLI"}'`,
      "https://api.example.test/v1"
    )
    if (!parsed.ok) throw new Error(parsed.issue)
    const form = formOfCurl(parsed.draft, { ...operationForm(null), description: DESCRIPTION })
    expect(form).toMatchObject({ method: "post", kind: "write", path: "/talepler/{id}", description: DESCRIPTION })
    expect(form.params.map((p) => [p.name, p.in, p.type])).toEqual([
      ["id", "path", "string"],
      ["acil", "query", "boolean"],
      ["etiket", "query", "array:integer"],
    ])
    expect(JSON.stringify(form)).not.toContain("GIZLI")
    expect(messages(form)).toEqual({})
  })

  it("beklenen araç adı sunucununkiyle aynı", () => {
    expect(expectedName("get", "/stok/{urun_kodu}")).toBe("get_stok_urun_kodu")
    expect(expectedName("post", "/v1.2//Talepler/")).toBe("post_v1_2_Talepler")
  })
})
