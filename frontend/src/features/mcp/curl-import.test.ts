import { describe, expect, it } from "vitest"

import { parseCurl, pathLooksSecret, type CurlDraft } from "./curl-import"

const BASE = "https://api.example.test/v1"

function draft(text: string, base = BASE): CurlDraft {
  const result = parseCurl(text, base)
  if (!result.ok) throw new Error(result.issue)
  return result.draft
}

describe("cURL → uç taslağı", () => {
  it("yöntem, temel adrese göre yol ve gövde şeması", () => {
    expect(
      draft(`curl -X POST ${BASE}/talepler \\
        -H 'Content-Type: application/json' \\
        -d '{"konu": "Yazıcı", "adet": 2, "not": null}'`)
    ).toEqual({
      method: "post",
      path: "/talepler",
      query: [],
      body: {
        type: "object",
        properties: { konu: { type: "string" }, adet: { type: "integer" }, not: {} },
        required: ["konu", "adet"],
      },
      outsideBase: false,
    })
  })

  it("sorgudan yalnız ad ve tür: baştaki sıfır metin, yineleme liste, değersiz parça atlanır", () => {
    const d = draft(`curl '${BASE}/stok?depo=Ankara&sayfa=2&kod=0042&acik=true&etiket=a&etiket=b&b1n4ry'`)
    expect(d).toMatchObject({ method: "get", path: "/stok", body: null })
    expect(d.query).toEqual([
      { name: "depo", type: "string", list: false },
      { name: "sayfa", type: "integer", list: false },
      { name: "kod", type: "string", list: false },
      { name: "acik", type: "boolean", list: false },
      { name: "etiket", type: "string", list: true },
    ])
  })

  it("sır ve değer sonuçta yok (G-K11)", () => {
    const result = parseCurl(
      `curl -sSL -u ali:GIZLI1 --oauth2-bearer GIZLI2 -b 'oturum=GIZLI3' --cookie GIZLI4 -HX-API-Key:GIZLI5 \\
        -H "Authorization: Bearer GIZLI6" -e https://GIZLI7.test/x -x http://GIZLI8.test --proxy-user GIZLI9 \\
        --url 'https://ali:GIZLI10@api.example.test/v1/kayit?anahtar=GIZLI11&GIZLI12#GIZLI13' \\
        --json '{"parola": "GIZLI14", "liste": ["GIZLI15"]}'`,
      BASE
    )
    expect(result).toMatchObject({ ok: true, draft: { method: "post", path: "/kayit", query: [{ name: "anahtar" }] } })
    expect(JSON.stringify(result)).not.toContain("GIZLI")
  })

  it("-G ile veri sorguya gider; kodlanan değerdeki & ad üretmez", () => {
    const d = draft(`curl -G ${BASE}/ara -d limit=5 --data-urlencode 'q=a&GIZLI=1' --data-urlencode GIZLI`)
    expect(d).toMatchObject({ method: "get", body: null })
    expect(d.query.map((q) => q.name)).toEqual(["limit", "q"])
  })

  it("--url-query sorgudur, gövde değil", () => {
    expect(draft(`curl ${BASE}/ara --url-query sayfa=1`)).toMatchObject({
      method: "get",
      query: [{ name: "sayfa", type: "integer" }],
    })
  })

  it.each([
    [`curl -XPUT ${BASE}/a -d'{"b":1}'`, "put"],
    [`curl --request PATCH "${BASE}/a" --data-raw "{\\"b\\":1}"`, "patch"],
    [`curl '${BASE}/a' --data-raw $'{"b":"it\\'s \\u0021"}'`, "post"],
    [`$ curl.exe ${BASE}/a --data-binary '{"b":1}' | jq .`, "post"],
  ])("yazım biçimi: %s", (text, method) => {
    const d = draft(text)
    expect(d).toMatchObject({ method, path: "/a" })
    expect(d.body).toMatchObject({ required: ["b"] })
  })

  it("tanınmayan uzun seçeneğin değeri adres sanılmaz: temel adresle eşleşen seçilir (security C3)", () => {
    expect(draft(`curl --yeni-secenek https://vekil.example.test/x ${BASE}/stok`)).toMatchObject({
      path: "/stok",
      outsideBase: false,
    })
    expect(draft(`curl --yeni-secenek deger ${BASE}/stok`).path).toBe("/stok")
    expect(parseCurl("curl --yeni-secenek https://a.example.test/x https://b.example.test/y", BASE)).toEqual({
      ok: false,
      issue: "unreadable",
    })
    // Tek adres belirsiz değil: başka adres yine işaretlenerek alınır
    expect(draft("curl --location https://a.example.test/x").outsideBase).toBe(true)
  })

  it("yolda {ad} okunur kalır; başka adres işaretlenir", () => {
    expect(draft(`curl ${BASE}/stok/{kod}`)).toMatchObject({ path: "/stok/{kod}", outsideBase: false })
    expect(draft("curl https://api.example.test/v10/stok")).toMatchObject({ path: "/v10/stok", outsideBase: true })
    expect(draft("curl https://test.example.test/v1/stok")).toMatchObject({ path: "/stok", outsideBase: true })
    expect(draft(`curl ${BASE}`)).toMatchObject({ path: "/", outsideBase: false })
  })

  it.each([
    ["wget https://api.example.test", "unreadable"],
    [`curl '${BASE}/a`, "unreadable"],
    ["curl api.example.test/a", "no_url"],
    ["curl -H https://GIZLI.test", "no_url"],
    [`curl -X DELETE ${BASE}/a`, "unsupported_method"],
    [`curl -I ${BASE}/a`, "unsupported_method"],
    [`curl ${BASE}/a -F dosya=@a.pdf`, "unsupported_body"],
    [`curl ${BASE}/a -d @govde.json`, "unsupported_body"],
    [`curl ${BASE}/a -d 'a=1&b=2'`, "unsupported_body"],
    [`curl ${BASE}/a --data-urlencode a=1`, "unsupported_body"],
    [`curl -X GET ${BASE}/a -d '{"a":1}'`, "body_in_get"],
  ])("%s → %s", (text, issue) => {
    expect(parseCurl(text, BASE)).toEqual({ ok: false, issue })
  })
})

describe("yolda anahtar uyarısı", () => {
  it.each([
    "/bot123456:AAE-abcdefGHI/sendMessage",
    "/hooks/9f8e7d6c5b4a39281706f5e4d3c2b1a0",
    "/k/sk_live_4eC39HqLyjWDarjtT1",
  ])("uyarır: %s", (path) => expect(pathLooksSecret(path)).toBe(true))
  it.each([
    "/stok/{urun_kodu}",
    "/v1/musteri-siparis-listesi-2026",
    "/kayit/10423",
    "/{cok_uzun_bir_parametre_adi_1234567890}",
  ])("uyarmaz: %s", (path) => expect(pathLooksSecret(path)).toBe(false))
})
