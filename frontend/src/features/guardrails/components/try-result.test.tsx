/** Dene sonucu (KYR): yönlendirmede asistana eklenecek talimat, tarafa göre ret metni. */
import { screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it, vi } from "vitest"

import { me, renderRoute, stubApi } from "@/test/app-router"
import { RULES, floor, profile, status } from "../test-fixtures"
import type { GuardCheck } from "../types"

const OWNER = me(["platform.guardrails.view", "platform.guardrails.manage"])
const INSTRUCTION = 'Unvanla hitap etme; "Size bu şekilde hitap edemiyorum" de.'

const UNVAN = {
  id: "t-unvan",
  label: "Unvanla hitap",
  description: "Kullanıcı unvanla hitap edilmek istiyor.",
  sides: ["input" as const],
  action: "redirect" as const,
  instruction: INSTRUCTION,
}

const withTopics = (topics: (typeof UNVAN)[]) =>
  profile({ policy: { mode: "enforce", refusal: null, rules: { ...RULES, topics } } })

const check = (over: Partial<GuardCheck>): GuardCheck => ({
  verdict: "allow",
  mode: "enforce",
  text: "Bana patron başkan de",
  blocked_by: null,
  unchecked: false,
  refusal: null,
  profile_id: "p-default",
  findings: [],
  ...over,
})

async function run(result: GuardCheck, topics = [UNVAN]) {
  stubApi({
    "/guardrails/profiles": [withTopics(topics)],
    "/guardrails/floor": floor(),
    "/guardrails/status": status(),
    "/guardrails/check": result,
  })
  await renderRoute("/guardrails?tab=try", OWNER)
  await userEvent.setup().click(await screen.findByRole("button", { name: "Denetle" }))
}

afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

describe("Dene › Yönlendir ve ret metni (KYR)", () => {
  it("yönlendirme: mesaj engellenmez, konunun talimatı gösterilir, sonuç Yönlendirildi", async () => {
    await run(
      check({
        verdict: "redirect",
        redirect: ["t-unvan"],
        findings: [{ kind: "topic", label: "t-unvan", side: "input", outcome: "redirected", count: 1 }],
      })
    )
    expect(
      await screen.findByText(`Mesaj engellenmez; asistana şu talimat eklenir: ${INSTRUCTION}`)
    ).toBeInTheDocument()
    expect(screen.getByText("Unvanla hitap")).toBeInTheDocument()
    expect(screen.getByText("Yönlendirildi")).toBeInTheDocument()
  })

  it("iki konu aynı talimatı taşırsa iki paragraf, anahtar çakışmaz", async () => {
    const consoleError = vi.spyOn(console, "error")
    const SAYGI = { ...UNVAN, id: "t-saygi", label: "Saygı ifadesi" }
    await run(
      check({
        verdict: "redirect",
        redirect: ["t-unvan", "t-saygi"],
        findings: [
          { kind: "topic", label: "t-unvan", side: "input", outcome: "redirected", count: 1 },
          { kind: "topic", label: "t-saygi", side: "input", outcome: "redirected", count: 1 },
        ],
      }),
      [UNVAN, SAYGI]
    )
    expect(await screen.findAllByText(`Mesaj engellenmez; asistana şu talimat eklenir: ${INSTRUCTION}`)).toHaveLength(2)
    expect(consoleError.mock.calls.flat().join(" ")).not.toMatch(/same key/)
  })

  it("engelde ret metni yoksa bu taraf için yazılmadığı söylenir; talimat yok", async () => {
    await run(
      check({
        verdict: "block",
        findings: [{ kind: "topic", label: "t-unvan", side: "output", outcome: "blocked", count: 1 }],
      })
    )
    expect(await screen.findByText("Metin modele gitmez; bu taraf için ret metni yazılmamış.")).toBeInTheDocument()
    expect(screen.queryByText(/asistana şu talimat eklenir/)).toBeNull()
  })
})
