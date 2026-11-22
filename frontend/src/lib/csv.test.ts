import { describe, expect, it } from "vitest"

import { toCsv } from "./csv"

describe("toCsv", () => {
  it("BOM, ; ayraç, CRLF; gerekirse tırnak ve tırnak kaçışı", () => {
    expect(toCsv(["Soru", "Olmazsa olmaz"], [["Kaç gün?", "14; 20"]])).toBe(
      '\uFEFFSoru;Olmazsa olmaz\r\nKaç gün?;"14; 20"\r\n'
    )
    expect(toCsv(["a"], [['dedi ki "evet"'], ["iki\nsatır"]])).toBe('\uFEFFa\r\n"dedi ki ""evet"""\r\n"iki\nsatır"\r\n')
  })

  it.each([
    ['=HYPERLINK("http://x")', '"\'=HYPERLINK(""http://x"")"'],
    ["+90 555", '"\'+90 555"'],
    ["-2+3", '"\'-2+3"'],
    ["@SUM(A1)", '"\'@SUM(A1)"'],
    ["\tsekme", '"\'\tsekme"'],
    ["\rsatır", '"\'\rsatır"'],
  ])("formülle başlayan metin hücresi etkisizleşir: %j", (value, expected) => {
    expect(toCsv(["h"], [[value]])).toBe(`\uFEFFh\r\n${expected}\r\n`)
  })

  it("sayı hücreleri bozulmaz; ondalık virgül; boş hücre", () => {
    expect(toCsv(["n", "x", "y", "z"], [[-5, 0.5, null, undefined]])).toBe("\uFEFFn;x;y;z\r\n-5;0,5;;\r\n")
  })

  it("ortasında formül karakteri olan metin olduğu gibi kalır", () => {
    expect(toCsv(["e"], [["ayse@example.com"], ["a-b"]])).toBe("\uFEFFe\r\nayse@example.com\r\na-b\r\n")
  })
})
