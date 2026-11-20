import { describe, expect, it } from "vitest"

import { collectionLevels } from "./access"

describe("koleksiyon kademesi (YT3)", () => {
  it("kapsayan sıra: siler ⊃ düzenler ⊃ görür ⊃ kullanır; erişim değişikliği gruplar dönünce", () => {
    expect(collectionLevels({ access: "use", view_groups: null })).toEqual({
      view: false,
      edit: false,
      delete: false,
      changeAccess: false,
    })
    expect(collectionLevels({ access: "edit", view_groups: null })).toMatchObject({
      view: true,
      edit: true,
      delete: false,
    })
    expect(collectionLevels({ access: "delete", view_groups: [] })).toEqual({
      view: true,
      edit: true,
      delete: true,
      changeAccess: true,
    })
  })
})
