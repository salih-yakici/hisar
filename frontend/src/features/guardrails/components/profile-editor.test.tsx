/** Profil düzenleyici › engel metinleri (KYR K1): mesaj ve cevap için iki metin, boşsa null gider. */
import { screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it, vi } from "vitest"

import { apiError, me, renderRoute, stubApi } from "@/test/app-router"
import { floor, profile, status } from "../test-fixtures"

const OWNER = me(["platform.guardrails.view", "platform.guardrails.manage", "platform.guardrails.floor"])
const MESSAGE = "Mesaj engellendiğinde gösterilecek metin"
const ANSWER = "Cevap engellendiğinde gösterilecek metin"

afterEach(() => vi.unstubAllGlobals())

const writes = (fetch: ReturnType<typeof stubApi>) =>
  (fetch.mock.calls as unknown as [string, RequestInit | undefined][])
    .filter(([url, init]) => url.endsWith("/guardrails/profiles/p-default") && init?.method === "PUT")
    .map(([, init]) => JSON.parse(String(init?.body)) as { policy: Record<string, unknown> })

describe("Profil › Engel metinleri (KYR)", () => {
  it("kayıtlı iki metin alanlara gelir; değişiklik iki alanla gider", async () => {
    const saved = profile()
    saved.policy = { ...saved.policy, refusal: "Mesaj metni.", refusal_output: "Cevap metni." }
    const fetch = stubApi({
      "/guardrails/profiles": [saved],
      "/guardrails/floor": floor(),
      "/guardrails/status": status(),
      "/guardrails/profiles/p-default": saved,
    })
    await renderRoute("/guardrails?profile=p-default", OWNER)
    const user = userEvent.setup()
    expect(await screen.findByRole("heading", { name: "Engel metinleri" })).toBeInTheDocument()
    const message = screen.getByRole("textbox", { name: MESSAGE })
    const answer = screen.getByRole("textbox", { name: ANSWER })
    expect(message).toHaveValue("Mesaj metni.")
    expect(answer).toHaveValue("Cevap metni.")
    expect(answer).toHaveAttribute(
      "placeholder",
      "Örn. Bu konuda yardımcı olamıyorum. Sorularınız için BT destek hattını arayabilirsiniz."
    )
    expect(
      screen.getByText(
        "Asistanın cevabı engellendiğinde bu metin gösterilir. Boş bırakırsan mesaj metni kullanılır; o da boşsa genel engel iletisi."
      )
    ).toBeInTheDocument()
    await user.clear(answer)
    await user.clear(message)
    await user.type(message, "  Yardımcı olamıyorum. ")
    await user.click(screen.getByRole("button", { name: "Kaydet" }))
    await waitFor(() => expect(writes(fetch)).toHaveLength(1))
    expect(writes(fetch)[0].policy).toMatchObject({ refusal: "Yardımcı olamıyorum.", refusal_output: null })
  })

  it("eski profil (cevap metni yok) boş alanla açılır", async () => {
    stubApi({ "/guardrails/profiles": [profile()], "/guardrails/floor": floor(), "/guardrails/status": status() })
    await renderRoute("/guardrails?profile=p-default", OWNER)
    expect(await screen.findByRole("textbox", { name: ANSWER })).toHaveValue("")
  })
})

describe("Yeni profil › Idempotency-Key", () => {
  it("sunucu cevap veremediyse aynı anahtar, kesin redde yeni anahtar", async () => {
    let reply: Parameters<typeof stubApi>[0][string] = []
    const fetch = stubApi({
      "/guardrails/profiles": () => reply,
      "/guardrails/floor": floor(),
      "/guardrails/status": status(),
    })
    await renderRoute("/guardrails", OWNER)
    const user = userEvent.setup()
    await user.click((await screen.findAllByRole("button", { name: "Yeni profil" }))[0])
    await user.type(await screen.findByRole("textbox", { name: "Ad" }), "Destek")
    const posts = () =>
      (fetch.mock.calls as unknown as [string, RequestInit | undefined][]).filter(([, init]) => init?.method === "POST")
    const replies = [
      apiError(503, "service_unavailable"),
      apiError(409, "idempotency_in_progress"),
      apiError(409, "guard_profile_name_taken"),
      apiError(503, "service_unavailable"),
    ]
    for (const [i, next] of replies.entries()) {
      reply = next
      await user.click(await screen.findByRole("button", { name: "Kaydet" }))
      await waitFor(() => expect(posts()).toHaveLength(i + 1))
    }
    const [first, second, third, fourth] = posts().map(([, init]) => new Headers(init?.headers).get("Idempotency-Key"))
    expect([second, third]).toEqual([first, first])
    expect(fourth).not.toBe(first)
  })
})
