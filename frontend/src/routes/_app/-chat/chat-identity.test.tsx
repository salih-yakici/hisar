/** Sohbet › kurumun genel asistana verdiği ad ve simge (IKK Kabul 4): karşılama, seçici, yazan ve sesli görüşme. */
import { screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest"

import { me, renderRoute } from "@/test/app-router"
import { ask, ASSISTANT, expectBlank, routes, stubChat, TENANT } from "./chat-resume.fixture"

const MEMBER = me(["conversations.chat.use"])
const PAGE = "/chat?assistant=general"
const NAMED = { ...TENANT, general_assistant_name: "Ada", general_assistant_avatar: "preset:orbit-teal" }
const PICK = "Kiminle konuşacağını seç"

beforeEach(() => sessionStorage.clear())
afterEach(() => vi.unstubAllGlobals())

describe("Sohbet › asistanın adı", () => {
  it("adlı kurum: karşılama, seçici ve cevap yazan bu ad ve simgeyle", async () => {
    const runs = stubChat(routes({ "/tenants/me": NAMED }))
    await renderRoute(PAGE, MEMBER)
    expect(await screen.findByRole("heading", { name: "Merhaba, ben Ada" })).toBeInTheDocument()
    expect(screen.getByText("Sana nasıl yardım edebilirim?")).toBeInTheDocument()
    // Erişilebilir ad yapay zekâ olduğunu söyler (ADR-039)
    const avatars = screen.getAllByRole("img", { name: "Ada (yapay zekâ asistanı)" })
    avatars.forEach((a) => expect(a.querySelector(".lucide-orbit")).not.toBeNull())
    await userEvent.click(screen.getByRole("button", { name: PICK }))
    expect(screen.getByRole("option", { name: /Ada/ })).toBeInTheDocument()
    expect(screen.queryByRole("option", { name: /Genel asistan/ })).toBeNull()
    await userEvent.keyboard("{Escape}")
    await ask("Merhaba")
    await waitFor(() => expect(runs).toHaveLength(1))
    expect(await screen.findByText("Ada yazıyor…")).toBeInTheDocument()
  })

  it("adsız kurum: bugünkü karşılama ve Genel asistan", async () => {
    stubChat(routes())
    await renderRoute(PAGE, MEMBER)
    await expectBlank()
    await userEvent.click(screen.getByRole("button", { name: PICK }))
    const option = screen.getByRole("option", { name: /Genel asistan/ })
    expect(within(option).getByRole("img", { hidden: true }).querySelector(".lucide-sparkles")).not.toBeNull()
  })

  it("adlı kurumda başka asistanın karşılaması değişmez", async () => {
    stubChat(routes({ "/tenants/me": NAMED }))
    await renderRoute(`/chat?assistant=${ASSISTANT.id}`, MEMBER)
    await expectBlank()
  })
})
