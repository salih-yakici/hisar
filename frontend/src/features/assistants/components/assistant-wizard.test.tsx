import { screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it, vi } from "vitest"

import { me, renderRoute, stubApi } from "@/test/app-router"

const ADMIN = me(["studio.assistants.manage"])

afterEach(() => {
  vi.unstubAllGlobals()
  sessionStorage.clear()
})

describe("sihirbaz › yeni asistanın arama kipi (AKK)", () => {
  it("boş sihirbaz “Model karar versin” (auto) ile başlar; Önerilen rozeti auto'da", async () => {
    // Katalog boş döner; öteki uçlar beklemede kalır (kartın görünmesi için gerekmez)
    stubApi({ "/catalog/assistants": [] })
    await renderRoute("/assistants/new?from=blank&step=capabilities", ADMIN)
    const user = userEvent.setup()
    await user.click(await screen.findByRole("button", { name: /Araçlar/ }))
    await user.click(screen.getByRole("checkbox", { name: /Dokümanlarda ara/ }))

    const auto = screen.getByRole("radio", { name: /Model karar versin/ })
    expect(auto).toBeChecked()
    expect(auto.closest("label")).toHaveTextContent("Önerilen")
    expect(screen.getByRole("radio", { name: /Her soruda ara/ })).not.toBeChecked()
    expect(screen.getByRole("radio", { name: /Gerektiğinde ara/ })).not.toBeChecked()
  })
})
