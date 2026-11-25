import { act, render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { beforeEach, describe, expect, it } from "vitest"

import {
  SessionOwnerProvider,
  asString,
  clearAllSessions,
  draftOver,
  readSession,
  useSessionState,
  writeSession,
} from "./session-state"

const AYSE = "t1/ayse@example.com"
const MEHMET = "t1/mehmet@example.com"
const DRAFT = "draft:chat"

function Draft() {
  const [draft, setDraft] = useSessionState(DRAFT, "", asString)
  return <input aria-label="Taslak" value={draft} onChange={(e) => setDraft(e.target.value)} />
}

const renderAs = (owner: string | undefined) =>
  render(
    <SessionOwnerProvider owner={owner}>
      <Draft />
    </SessionOwnerProvider>
  )

describe("oturum taslakları", () => {
  beforeEach(() => sessionStorage.clear())

  it("taslak sahibinin anahtarında tutulur, aynı kullanıcı dönünce okunur", async () => {
    const view = renderAs(AYSE)
    await userEvent.type(screen.getByLabelText("Taslak"), "gizli not")
    view.unmount()
    renderAs(AYSE)
    expect(screen.getByLabelText("Taslak")).toHaveValue("gizli not")
  })

  it("çıkış yapılmadan başka kullanıcı girerse öncekinin taslağını görmez ve taslak silinir", async () => {
    const view = renderAs(AYSE)
    await userEvent.type(screen.getByLabelText("Taslak"), "gizli not")
    view.unmount()
    renderAs(MEHMET)
    expect(screen.getByLabelText("Taslak")).toHaveValue("")
    expect(readSession(DRAFT, null, AYSE, asString)).toBeNull()
  })

  it("çıkışta bütün oturum taslakları silinir; uygulama dışı anahtarlara dokunulmaz", () => {
    writeSession(DRAFT, "a", AYSE)
    writeSession("wizard", { name: "b" }, MEHMET)
    sessionStorage.setItem("other-app", "x")
    act(() => clearAllSessions())
    expect(readSession(DRAFT, null, AYSE, asString)).toBeNull()
    expect(readSession("wizard", null, MEHMET, asString)).toBeNull()
    expect(sessionStorage.getItem("other-app")).toBe("x")
  })

  it("sahip bilinmiyorsa taslak depoya yazılmaz", async () => {
    renderAs(undefined)
    await userEvent.type(screen.getByLabelText("Taslak"), "x")
    expect(screen.getByLabelText("Taslak")).toHaveValue("x")
    expect(sessionStorage.length).toBe(0)
  })
})

describe("draftOver (sihirbaz taslağı)", () => {
  const base = {
    name: "",
    prompt: "Varsayılan",
    temperature: 0.2,
    tools: [] as string[],
    voice: { enabled: false },
    note: null as string | null,
  }

  it("yarım ve henüz geçersiz alanlar korunur; tabanda olmayan anahtar ve JS tipi tutmayan alan alınmaz", () => {
    const draft = { name: "", prompt: "x".repeat(50_000), temperature: "sıcak", tools: ["web"], extra: 1, note: "not" }
    expect(draftOver(base, draft)).toEqual({ ...base, prompt: "x".repeat(50_000), tools: ["web"], note: "not" })
  })

  it("nesne değilse taban döner; okuma taslağı tabanın üstüne yazar", () => {
    expect(draftOver(base, "bozuk")).toBe(base)
    writeSession("wizard", { name: "Destek" }, AYSE)
    expect(readSession("wizard", base, AYSE, (raw) => draftOver(base, raw))).toEqual({ ...base, name: "Destek" })
  })
})
