import { act, render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { beforeEach, describe, expect, it } from "vitest"

import { SessionOwnerProvider, clearAllSessions, readSession, useSessionState, writeSession } from "./session-state"

const AYSE = "t1/ayse@example.com"
const MEHMET = "t1/mehmet@example.com"
const DRAFT = "draft:chat"

function Draft() {
  const [draft, setDraft] = useSessionState(DRAFT, "")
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
    expect(readSession(DRAFT, null, AYSE)).toBeNull()
  })

  it("çıkışta bütün oturum taslakları silinir; uygulama dışı anahtarlara dokunulmaz", () => {
    writeSession(DRAFT, "a", AYSE)
    writeSession("wizard", { name: "b" }, MEHMET)
    sessionStorage.setItem("other-app", "x")
    act(() => clearAllSessions())
    expect(readSession(DRAFT, null, AYSE)).toBeNull()
    expect(readSession("wizard", null, MEHMET)).toBeNull()
    expect(sessionStorage.getItem("other-app")).toBe("x")
  })

  it("sahip bilinmiyorsa taslak depoya yazılmaz", async () => {
    renderAs(undefined)
    await userEvent.type(screen.getByLabelText("Taslak"), "x")
    expect(screen.getByLabelText("Taslak")).toHaveValue("x")
    expect(sessionStorage.length).toBe(0)
  })
})
