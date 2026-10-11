import { describe, expect, it } from "vitest"

import { argsText, isAgentic, parseArgs, splitList } from "./agent-case"

describe("agent-case", () => {
  it("argüman örüntüleri metin ↔ sözlük", () => {
    const args = { jql: "re:project\\s*=\\s*SCRUM", limit: "=10" }
    expect(parseArgs(argsText(args))).toEqual(args)
    expect(parseArgs("jql: re:a;b; proje: SCRUM")).toEqual({ jql: "re:a;b", proje: "SCRUM" })
    expect(parseArgs("  ")).toEqual({})
    expect(parseArgs("yalnızca metin")).toEqual({})
  })
  it("liste ve ajan sorusu", () => {
    expect(splitList("a, b\nc,,")).toEqual(["a", "b", "c"])
    expect(isAgentic({ expect_tools: [], forbid_tools: [], behavior: null })).toBe(false)
    expect(isAgentic({ behavior: "refuses" })).toBe(true)
    expect(isAgentic({ max_steps: 3 })).toBe(true)
  })
})
