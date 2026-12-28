/** Playground › kayıtlı ayarlarla sohbet, cevap sürerken ekran değişince (SSD adım 2; ortak kod Sohbet'le aynı). */
import { screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, beforeEach, expect, it, vi } from "vitest"

import { me, renderRoute } from "@/test/app-router"
import { N, routes, settle, stubChat } from "../-chat/chat-resume.fixture"

const ADMIN = me(["studio.assistants.manage", "conversations.chat.use"])
const ID = "00000000-0000-4000-8000-000000000001"
const ASSISTANT = {
  id: ID,
  slug: "satis",
  name: "Satış raporu asistanı",
  published_version: 1,
  collection_ids: [],
  updated_at: "2026-12-19T10:00:00Z",
  definition: { model: "strong", temperature: 0.2, system_prompt: "x", tools: [], voice: null, code_exec: false },
}
const ask = async (text: string) =>
  userEvent.type(await screen.findByRole("textbox", { name: "Asistanı dene" }), `${text}{Enter}`)

beforeEach(() => sessionStorage.clear())
afterEach(() => vi.unstubAllGlobals())

it("ilk cevap dönünce adrese yazılır, sonraki ileti sürer; cevap sürerken Yeni sohbet boş kalır", async () => {
  const runs = stubChat(routes({ "/assistants": [ASSISTANT], "/catalog/assistants": [], "/collections": [] }))
  const { router } = await renderRoute(`/playground?assistant=${ID}`, ADMIN)
  await ask("Bir")
  await router.navigate({ to: "/projects" })
  runs[0].finish("Birinci cevap", N)
  await settle()
  await router.navigate({ to: "/playground" })
  expect(await screen.findByText("Birinci cevap")).toBeInTheDocument()
  await waitFor(() => expect(router.state.location.search).toEqual({ assistant: ID, conversation: N }))
  await ask("İki")
  expect(runs[1].body).toEqual({ message: "İki", conversation_id: N })
  await userEvent.click(screen.getByRole("button", { name: "Yeni sohbet" }))
  await waitFor(() => expect(router.state.location.search).toEqual({ assistant: ID }))
  runs[1].finish("Geç cevap", N)
  await settle()
  expect(router.state.location.search).toEqual({ assistant: ID })
  await ask("Üç")
  expect(runs[2].body).toEqual({ message: "Üç" })
})

it("ilk cevap sürerken başka konuşma, sonra Yeni sohbet: ekran boşalır, geç cevap gelmez, sonraki ileti yeni konuşma açar", async () => {
  const runs = stubChat(routes({ "/assistants": [ASSISTANT], "/catalog/assistants": [], "/collections": [] }))
  const { router } = await renderRoute(`/playground?assistant=${ID}`, ADMIN)
  await ask("Bir")
  // İlk cevap sürerken Yeni sohbet düğmesi pasif: önce geçmişten başka konuşma açılır
  expect(screen.getByRole("button", { name: "Yeni sohbet" })).toBeDisabled()
  await userEvent.click(screen.getByRole("button", { name: /^Geçmiş/ }))
  await userEvent.click(await screen.findByRole("button", { name: /^Bütçe(?! sohbetini)/ }))
  await screen.findByText("Bütçe cevabı")
  await userEvent.click(screen.getByRole("button", { name: "Yeni sohbet" }))
  await waitFor(() => expect(screen.queryByText("Bütçe cevabı")).toBeNull())
  expect(screen.queryByText("Bir")).toBeNull()
  runs[0].finish("Geç cevap", N)
  await settle()
  expect(screen.queryByText("Geç cevap")).toBeNull()
  expect(router.state.location.search).toEqual({ assistant: ID })
  await ask("İki")
  expect(runs[1].body).toEqual({ message: "İki" })
})
