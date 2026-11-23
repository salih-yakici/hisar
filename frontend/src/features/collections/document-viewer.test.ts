import { describe, expect, it } from "vitest"

import { groupSections } from "@/features/collections/components/document-viewer-button"

const s = (heading: string[], from: number | null, to: number | null, content: string) => ({
  heading_path: heading,
  page_from: from,
  page_to: to,
  content,
})

describe("groupSections", () => {
  it("ardışık aynı başlığı birleştirir, sayfa aralığını genişletir", () => {
    const groups = groupSections([
      s(["İzin", "Yıllık"], 1, 1, "a"),
      s(["İzin", "Yıllık"], 2, 3, "b"),
      s(["Ücret"], null, null, "c"),
      s(["İzin", "Yıllık"], 4, null, "d"),
    ])
    expect(groups).toEqual([
      { heading: ["İzin", "Yıllık"], from: 1, to: 3, texts: ["a", "b"] },
      { heading: ["Ücret"], from: null, to: null, texts: ["c"] },
      { heading: ["İzin", "Yıllık"], from: 4, to: 4, texts: ["d"] },
    ])
  })
})
