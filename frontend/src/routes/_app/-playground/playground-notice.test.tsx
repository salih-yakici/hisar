/** Playground › Dene › saklama notu ve Yeni sohbet (SBN): kurumda soru konuları açıkken yayındaki sürümle denemede not
 * "Verilerin nasıl saklanır" penceresinde aynen madde olarak; kaydedilmemiş ayarla denemede (geçmişe yazılmaz) düğme
 * yok. "Yeni sohbet" yazma kutusunda değil, yalnız konuşma çubuğunda. */
import { screen, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it, vi } from "vitest"

import { QUESTION_NOTICE } from "@/features/tenant/question-notice"
import { me, renderRoute, stubApi, type Routes } from "@/test/app-router"

const ADMIN = me(["studio.assistants.manage", "conversations.chat.use"])
const PAGE = "/playground?assistant=00000000-0000-4000-8000-000000000001"
const NOTICE_BUTTON = "Verilerin nasıl saklanır"
const ASSISTANT = {
  id: "00000000-0000-4000-8000-000000000001",
  slug: "satis",
  name: "Satış raporu asistanı",
  description: "Satış raporlarını okur.",
  template_name: null,
  template_slug: null,
  verified: false,
  access: "edit",
  avatar: null,
  archived_at: null,
  published_version: 1,
  has_unpublished_changes: false,
  template_update: null,
  allowed_groups: [],
  collection_ids: [],
  updated_at: "2026-12-19T10:00:00Z",
  definition: { model: "strong", temperature: 0.2, system_prompt: "x", tools: [], voice: null, code_exec: false },
}
const routes: Routes = {
  "/tenants/me": {
    id: "t1",
    name: "Örnek A.Ş.",
    slug: "ornek",
    general_assistant: true,
    question_insights: true,
    limits: { chat_attachments_per_message: 3, voice_call_retention_days: 30, image_input_allowed: 1 },
    timezone: "UTC",
  },
  "/assistants": [ASSISTANT],
  "/models": [
    { role: "strong", name: "Qwen 4", context: 65536, vision: { max_images: 4 } },
    { role: "medium", name: "Qwen 3", context: 32768, vision: null },
  ],
  "/conversations": [],
  "/collections": [],
  "/catalog/assistants": [],
}

afterEach(() => {
  vi.unstubAllGlobals()
  sessionStorage.clear() // deneme ayarları sekmede kalır (useSessionState)
})

describe("Playground › Dene › saklama notu (SBN)", () => {
  it("yayındaki sürüm: not pencerede aynen madde olarak; Yeni sohbet yalnız çubukta", async () => {
    stubApi(routes)
    await renderRoute(PAGE, ADMIN)
    await screen.findByRole("textbox", { name: "Asistanı dene" })
    expect(screen.getAllByRole("button", { name: "Yeni sohbet" })).toHaveLength(1) // ConversationBar
    await userEvent.click(await screen.findByRole("button", { name: NOTICE_BUTTON }))
    const dialog = await screen.findByRole("dialog", { name: NOTICE_BUTTON })
    expect(within(dialog).getByRole("listitem")).toHaveTextContent(QUESTION_NOTICE)
  })

  it("koşu ayrıntısı kaydediliyorsa kendi notu da maddede (KAY)", async () => {
    stubApi({ ...routes, "/tenants/me": { ...(routes["/tenants/me"] as object), run_detail: true } })
    await renderRoute(PAGE, ADMIN)
    await userEvent.click(await screen.findByRole("button", { name: NOTICE_BUTTON }))
    const dialog = await screen.findByRole("dialog", { name: NOTICE_BUTTON })
    expect(
      within(dialog)
        .getAllByRole("listitem")
        .map((li) => li.textContent)
    ).toEqual([
      QUESTION_NOTICE,
      expect.stringMatching(/komutları, aramaları ve sonuçlarını maskeleyerek denetim için saklıyor/),
    ])
  })

  it("kaydedilmemiş ayarla deneme: not düğmesi yok, Yeni sohbet yine yalnız çubukta", async () => {
    stubApi(routes)
    await renderRoute(PAGE, ADMIN)
    await screen.findByRole("button", { name: NOTICE_BUTTON }) // önce yayındaki sürümde görünür
    const user = userEvent.setup()
    await user.click(screen.getByRole("button", { name: "Ayarlar" }))
    await user.selectOptions(await screen.findByRole("combobox", { name: "Model" }), "medium")
    await user.keyboard("{Escape}")
    expect(await screen.findByText("Kaydedilmemiş ayarlarla deneme: bu sohbet geçmişe yazılmaz.")).toBeInTheDocument()
    await screen.findByRole("textbox", { name: "Asistanı dene" })
    expect(screen.queryByRole("button", { name: NOTICE_BUTTON })).toBeNull()
    expect(screen.getAllByRole("button", { name: "Yeni sohbet" })).toHaveLength(1)
  })
})

describe("Playground › Dene › sesli görüşme", () => {
  it("tek adım; mikrofon hatasında başlangıç ekranı ortalanmaz, başlık yok (GDS not 17)", async () => {
    const voiced = { ...ASSISTANT, definition: { ...ASSISTANT.definition, voice: { enabled: true } } }
    stubApi({ ...routes, "/assistants": [voiced] })
    await renderRoute(PAGE, ADMIN)
    await userEvent.click(await screen.findByRole("button", { name: "Sesli konuş" }))
    const stage = await screen.findByRole("region", { name: "Sesli görüşme" })
    expect(await within(stage).findByRole("alert")).toHaveTextContent("Mikrofon bulunamadı")
    expect(within(stage).getByRole("button", { name: "Görüşmeyi başlat" })).toBeInTheDocument()
    expect(within(stage).queryByRole("heading")).toBeNull()
    expect(stage).not.toHaveClass("justify-center")
  })
})
