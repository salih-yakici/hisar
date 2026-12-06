import { describe, expect, it } from "vitest"

import {
  cleanSampling,
  filledSampling,
  samplingForModel,
  samplingIssues,
  samplingParamsFor,
} from "@/lib/models/sampling"

const topK = { name: "top_k" as const, integer: true, low: 1, high: 100, default: 20 }
const topP = { name: "top_p" as const, integer: false, low: 0.05, high: 1, default: 0.8, step: 0.05 }

describe("cleanSampling (MAY; arka uç clean_sampling aynası)", () => {
  it("şemadaki geçerli değerler kalır, uçlar dahil", () => {
    expect(cleanSampling({ top_k: 1, top_p: 1 }, [topK, topP])).toEqual({ top_k: 1, top_p: 1 })
    expect(cleanSampling({ top_k: 100, top_p: 0.05 }, [topK, topP])).toEqual({ top_k: 100, top_p: 0.05 })
  })

  it("şemada olmayan ad, boş, aralık dışı, sonsuz ve tamsayı alanda kesir düşer", () => {
    expect(cleanSampling({ top_k: 20, min_p: 0.1 }, [topK])).toEqual({ top_k: 20 })
    expect(cleanSampling({ top_k: null, top_p: undefined }, [topK, topP])).toEqual({})
    expect(cleanSampling({ top_k: 0, top_p: 1.5 }, [topK, topP])).toEqual({})
    expect(cleanSampling({ top_k: Infinity, top_p: NaN }, [topK, topP])).toEqual({})
    expect(cleanSampling({ top_k: 20.5 }, [topK])).toEqual({})
    expect(cleanSampling(null, [topK])).toEqual({})
  })

  it("şema yokken yalnızca dolu sayılar (filledSampling)", () => {
    expect(filledSampling({ top_k: 40, top_p: null })).toEqual({ top_k: 40 })
  })
})

describe("samplingForModel", () => {
  it("geçerli değer kalır, düşen alan null olur, olmayan alan eklenmez", () => {
    expect(samplingForModel({ top_k: 30, top_p: 0.9 }, [{ ...topK, high: 40 }])).toEqual({ top_k: 30, top_p: null })
    expect(samplingForModel({ top_k: 80 }, [{ ...topK, high: 40 }])).toEqual({ top_k: null })
  })
})

describe("samplingIssues", () => {
  it("yalnızca şemadaki dolu ve geçersiz alan hata verir; ileti aralığı söyler", () => {
    expect(samplingIssues({ top_k: 20, top_p: null, min_p: 9 }, [topK, topP])).toEqual([])
    expect(samplingIssues({ top_k: 500 }, [topK])).toEqual([
      { name: "top_k", message: "1 ile 100 arasında bir tam sayı yaz." },
    ])
    expect(samplingIssues({ top_p: 2 }, [topP])).toEqual([
      { name: "top_p", message: "0,05 ile 1 arasında bir sayı yaz." },
    ])
  })
})

describe("samplingParamsFor", () => {
  const models = [
    { role: "strong", name: "hisar-qwen3.8-27b", context: 65536, sampling: [topK] },
    { role: "medium", name: "hisar-qwen2.5-7b", context: 32768 },
  ]
  it("rolün şeması; şemasız rolde ve kurumda olmayan rolde boş; liste yoksa null", () => {
    expect(samplingParamsFor(models, "strong")).toEqual([topK])
    expect(samplingParamsFor(models, "medium")).toEqual([])
    expect(samplingParamsFor(models, "judge")).toEqual([])
    expect(samplingParamsFor(undefined, "strong")).toBeNull()
  })
})
