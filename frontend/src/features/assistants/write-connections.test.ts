import { describe, expect, it } from "vitest"

import type { Assistant } from "./types"
import { definitionOf, fromAssistant, newAssistantValues } from "./wizard-values"
import { withSystem, withWrite, writableSystems, type WriteValues } from "./write-connections"

const SOURCES = [
  { slug: "jira", write_tools: ["kayit_ac", "yorum_ekle"] },
  { slug: "erp", write_tools: ["siparis_ac", "yorum_ekle"] },
  { slug: "ik", write_tools: ["izin_yaz"] },
]
/** ARC öncesi asistan: yazma açık, liste yok. */
const OLD: WriteValues = {
  mcp: ["jira", "erp"],
  mcp_write: true,
  mcp_write_connections: null,
  api_write: "auto",
  api_auto_tools: ["kayit_ac", "yorum_ekle"],
}
const saved = (definition: object) =>
  fromAssistant({
    name: "BT",
    collection_ids: [],
    definition: { model: "strong", system_prompt: "x", tools: [], ...definition },
  } as unknown as Assistant)

describe("etkin yazma kümesi", () => {
  it("yazma kapalıysa boş, liste yoksa seçili hepsi, liste varsa kesişim", () => {
    expect(writableSystems({ ...OLD, mcp_write: false, mcp_write_connections: ["jira"] })).toEqual([])
    expect(writableSystems(OLD)).toEqual(["jira", "erp"])
    expect(writableSystems({ ...OLD, mcp_write_connections: ["erp", "silinmis"] })).toEqual(["erp"])
    expect(writableSystems({ ...OLD, mcp_write_connections: [] })).toEqual([])
  })
})

describe("seçim ve izin değişikliği (A-T8, A-K3)", () => {
  it("yalnız sistem eklenince bile açık listeye geçer; eskiler açık, yeni kapalı", () => {
    expect(withSystem(OLD, "ik", true, SOURCES)).toMatchObject({
      mcp: ["jira", "erp", "ik"],
      mcp_write: true,
      mcp_write_connections: ["jira", "erp"],
      api_auto_tools: ["kayit_ac", "yorum_ekle"],
    })
  })

  it("bir sistemin yazması kapanınca araçları otomatik listeden düşer; başka açık sistemde olan kalır (A-K7)", () => {
    const next = withWrite(OLD, "jira", false, SOURCES)
    expect(next).toMatchObject({ mcp_write: true, mcp_write_connections: ["erp"], api_write: "auto" })
    expect(next.api_auto_tools).toEqual(["yorum_ekle"])
  })

  it("sistem kaldırılınca da düşer; otomatik liste boşalırsa kip onaylıya iner", () => {
    const one = { ...OLD, mcp: ["jira"] }
    expect(withSystem(one, "jira", false, SOURCES)).toEqual({
      mcp: [],
      mcp_write: false,
      mcp_write_connections: [],
      api_write: "approve",
      api_auto_tools: [],
    })
  })

  it("kaldırılıp yeniden eklenen sistem kapalı döner", () => {
    const off = withSystem(OLD, "erp", false, SOURCES)
    expect(withSystem(off, "erp", true, SOURCES).mcp_write_connections).toEqual(["jira"])
  })
})

describe("form ↔ tanım", () => {
  it("dokunulmayan eski asistanda liste null kalır", () => {
    const d = definitionOf(saved({ mcp: ["jira"], mcp_write: true }), null)
    expect(d).toMatchObject({ mcp: ["jira"], mcp_write: true, mcp_write_connections: null })
  })

  it("liste varsa mcp_write listeden; boş liste yazmayı ve API kipini kapatır", () => {
    const open = saved({ mcp: ["jira", "erp"], mcp_write: true, mcp_write_connections: ["erp"], api_write: "approve" })
    expect(definitionOf(open, null)).toMatchObject({ mcp_write_connections: ["erp"], api_write: "approve" })
    expect(definitionOf({ ...open, mcp_write_connections: [] }, null)).toMatchObject({
      mcp_write: false,
      mcp_write_connections: [],
      api_write: "off",
    })
  })

  it("yeni asistan boş listeyle başlar: eski sekme taslağı yazmayı hepsine açamaz", () => {
    expect(newAssistantValues().mcp_write_connections).toEqual([])
  })
})
