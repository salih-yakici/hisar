import { describe, expect, it } from "vitest"

import { chatImages } from "@/features/conversations/images"

describe("chatImages (GR)", () => {
  it("hedef görüyor ve kurum açık → resim kabul edilir", () => {
    expect(chatImages(true, true)).toBe("allowed")
  })

  it("hedef görmüyor ya da bilinmiyor → görmesiz (kurum açık da olsa)", () => {
    expect(chatImages(false, true)).toBe("image_input_unsupported")
    expect(chatImages(null, true)).toBe("image_input_unsupported")
    expect(chatImages(undefined, true)).toBe("image_input_unsupported")
  })

  it("hedef görüyor, kurum kapalı → kurumda kapalı; ikisi birden → önce görmesiz", () => {
    expect(chatImages(true, false)).toBe("image_input_not_allowed")
    expect(chatImages(false, false)).toBe("image_input_unsupported")
  })
})
