import { readFileSync } from "node:fs"
import { join } from "node:path"
import { describe, expect, it } from "vitest"

import { retrievalModeValues } from "@/lib/api-types.gen"

import {
  DEFAULT_RETRIEVAL_MODE,
  NEW_ASSISTANT_RETRIEVAL_MODE,
  RECOMMENDED_RETRIEVAL_MODE,
  RETRIEVAL_MODES,
} from "./retrieval"

/** Üretilen portal şeması (`npm run gen:api`): backend `DefinitionIO.retrieval_mode` varsayılanı buradan okunur. */
const openapi = JSON.parse(readFileSync(join(import.meta.dirname, "../../lib/openapi.json"), "utf8")) as {
  components: { schemas: Record<string, { properties?: Record<string, { default?: unknown }> }> }
}
const schemas = openapi.components.schemas

describe("arama kipi değerleri (RM)", () => {
  it("ön yüz varsayılanı backend varsayılanıyla aynı (openapi.json; kayma yok)", () => {
    expect(schemas.DefinitionIO.properties?.retrieval_mode.default).toBe(DEFAULT_RETRIEVAL_MODE)
  })

  it("seçenekler üretilen değer kümesiyle aynı; sıra rank'tan, bilinen kiplerde routed, auto, always (S18 deseni)", () => {
    // Üretilen sıra auto, routed, always; ekrandaki sıra rank'tan gelir. Aynı rank sessizce üretilen sıraya düşerdi.
    // Yeni değer eklenince yalnızca küme ve rank denetimleri onu kapsar; bilinen üç kipin göreli sırası korunur.
    const values = RETRIEVAL_MODES.map((m) => m.value)
    expect(new Set(values)).toEqual(new Set(retrievalModeValues))
    expect(values.filter((v) => ["routed", "auto", "always"].includes(v))).toEqual(["routed", "auto", "always"])
    const ranks = RETRIEVAL_MODES.map((m) => m.rank)
    expect(new Set(ranks).size).toBe(ranks.length)
    expect(ranks).toEqual([...ranks].sort((a, b) => a - b))
  })

  it("anahtarsız tanım always kalır; yeni asistan auto ile başlar, rozet auto'da (AKK, K2, K4)", () => {
    expect(DEFAULT_RETRIEVAL_MODE).toBe("always")
    expect(NEW_ASSISTANT_RETRIEVAL_MODE).toBe("auto")
    expect(RECOMMENDED_RETRIEVAL_MODE).toBe("auto")
  })
})
