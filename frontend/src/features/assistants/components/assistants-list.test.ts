/** Asistan listesi süzgeci: arşiv görünümü, arama ve "yalnızca sesli" (ses kanalı açık olanlar). */
import { describe, expect, it } from "vitest"

import type { Assistant } from "../types"
import { visibleAssistants } from "./assistants-list"

const a = (name: string, voice: boolean, archived = false) =>
  ({
    name,
    slug: name.toLowerCase(),
    description: "",
    template_name: null,
    archived_at: archived ? "2026-11-01T00:00:00Z" : null,
    definition: { voice: voice ? { voice: "ebru" } : null },
  }) as unknown as Assistant

describe("asistan listesi süzgeci", () => {
  const list = [a("Destek", true), a("İK", false), a("Eski", true, true)]
  it("yalnızca sesli açıkken ses kanalı açık olanlar; arşiv ve arama birlikte", () => {
    expect(visibleAssistants(list, { archived: false, query: "", voiceOnly: false }).map((x) => x.name)).toEqual([
      "Destek",
      "İK",
    ])
    expect(visibleAssistants(list, { archived: false, query: "", voiceOnly: true }).map((x) => x.name)).toEqual([
      "Destek",
    ])
    expect(visibleAssistants(list, { archived: true, query: "", voiceOnly: true }).map((x) => x.name)).toEqual(["Eski"])
    expect(visibleAssistants(list, { archived: false, query: "ik", voiceOnly: true })).toEqual([])
  })
})
