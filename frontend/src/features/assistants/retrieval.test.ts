import { readFileSync } from "node:fs"
import { join } from "node:path"
import { describe, expect, it } from "vitest"

import { DEFAULT_RETRIEVAL_MODE, RECOMMENDED_RETRIEVAL_MODE, RETRIEVAL_MODES } from "./retrieval"

/** Üretilen portal şeması (`npm run gen:api`): backend `DefinitionIO.retrieval_mode` varsayılanı buradan okunur. */
const openapi = JSON.parse(readFileSync(join(import.meta.dirname, "../../lib/openapi.json"), "utf8")) as {
  components: { schemas: Record<string, { properties?: Record<string, { default?: unknown }>; enum?: unknown[] }> }
}
const schemas = openapi.components.schemas

describe("arama kipi değerleri (RM)", () => {
  it("ön yüz varsayılanı backend varsayılanıyla aynı (openapi.json; kayma yok)", () => {
    expect(schemas.DefinitionIO.properties?.retrieval_mode.default).toBe(DEFAULT_RETRIEVAL_MODE)
  })

  it("seçenekler backend değer kümesiyle aynı; önerilen kip varsayılan değil (K4, K10)", () => {
    expect(new Set(RETRIEVAL_MODES.map((m) => m.value))).toEqual(new Set(schemas.RetrievalMode.enum))
    expect(DEFAULT_RETRIEVAL_MODE).toBe("always")
    expect(RECOMMENDED_RETRIEVAL_MODE).toBe("routed")
  })
})
