import { describe, expect, it } from "vitest"

import { canAddSubgroup } from "./groups"
import { groupLimitsOf } from "./tenant-limits/hooks"

describe("grup kısıtları (YT3 K11)", () => {
  it("alt grup yolu group_depth_max segmenti aşmaz", () => {
    expect(canAddSubgroup("departman", 2)).toBe(true)
    expect(canAddSubgroup("departman/finans", 2)).toBe(false)
    expect(canAddSubgroup("departman/finans/muhasebe", 4)).toBe(true)
  })

  it("kurumun kısıtı, yoksa önerilen varsayılan", () => {
    expect(groupLimitsOf({ resource_groups_max: 5, group_depth_max: 3 })).toEqual({
      resourceGroupsMax: 5,
      groupDepthMax: 3,
    })
    expect(groupLimitsOf(undefined)).toEqual({ resourceGroupsMax: 20, groupDepthMax: 4 })
  })
})
