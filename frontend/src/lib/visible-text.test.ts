import { describe, expect, it } from "vitest"

import { visibleText } from "./visible-text"

describe("visibleText (K12)", () => {
  it.each([
    ["yazı yönü", "fatura\u202Efdp.exe", "fatura[U+202E]fdp.exe"],
    ["sıfır genişlik", "a\u200Bb\u2060c\uFEFF", "a[U+200B]b[U+2060]c[U+FEFF]"],
    ["etiket karakteri", "a\u{E0041}", "a[U+E0041]"],
    ["seçici", "a\u{E0100}\uFE0F", "a[U+E0100][U+FE0F]"],
    ["denetim", "a\u001B[31m\rb\u0000", "a[U+001B][31m[U+000D]b[U+0000]"],
    ["satır ayırıcı ve boş görünen harf", "a\u2028b\u3164", "a[U+2028]b[U+3164]"],
    ["emoji dışında birleştirici", "a\u200Db", "a[U+200D]b"],
  ])("%s görünür işarete döner", (_, text, shown) => expect(visibleText(text)).toBe(shown))

  it("düz metin, satır sonu, sekme ve emoji değişmez", () => {
    expect(visibleText("İğdır\tşöyle\r\nالعربية")).toBe("İğdır\tşöyle\nالعربية")
    expect(visibleText("❤️ 👩‍💻 👩🏽‍💻 🏳️‍🌈")).toBe("❤️ 👩‍💻 👩🏽‍💻 🏳️‍🌈")
  })
})
