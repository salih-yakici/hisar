import { describe, expect, it } from "vitest"

import { parseDomainList } from "./parse"

describe("toplu alan adı girdisi (IE)", () => {
  it("satır, virgül, noktalı virgül ve boşlukla ayırır; tırnak ve yorum satırı atılır", () => {
    const text = '# kurumun listesi\napi.firma.com.tr, *.firma.com.tr\n"pypi.org";  files.pythonhosted.org\r\n\n  '
    expect(parseDomainList(text)).toEqual(["api.firma.com.tr", "*.firma.com.tr", "pypi.org", "files.pythonhosted.org"])
  })
  it("boş girdi boş liste", () => {
    expect(parseDomainList(" \n , ")).toEqual([])
  })
})
