import { render } from "@testing-library/react"
import { describe, expect, it } from "vitest"

import { GeneratedArt, hashSeed } from "./generated-art"

describe("üretilmiş kart görseli", () => {
  it("aynı girdi aynı görsel, farklı girdi farklı", () => {
    const a = render(<GeneratedArt seed="İnsan Kaynakları" />).container.innerHTML
    const b = render(<GeneratedArt seed="İnsan Kaynakları" />).container.innerHTML
    const c = render(<GeneratedArt seed="Sözleşmeler" />).container.innerHTML
    const strip = (s: string) => s.replace(/(sky|shade)-[^")]+/g, "x")
    expect(strip(a)).toBe(strip(b))
    expect(strip(a)).not.toBe(strip(c))
    expect(hashSeed("x")).not.toBe(hashSeed("y"))
  })

  it("dekoratif: ekran okuyucudan gizli", () => {
    const svg = render(<GeneratedArt seed="x" />).container.querySelector("svg")
    expect(svg?.getAttribute("aria-hidden")).toBe("true")
  })
})
