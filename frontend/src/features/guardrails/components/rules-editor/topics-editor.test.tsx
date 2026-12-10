/** Yasak konular › Yönlendir (KYR): profilde var, tabanda yok; seçilince taraf kullanıcı mesajına kilitlenir, talimat
 * istenir ve konuya yazılır; kayıtlı konu ancak talimatlı ve yalnızca kullanıcı mesajındaysa yönlendirmeye geçer. */
import { useEffect, useState } from "react"
import { render, screen, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { describe, expect, it } from "vitest"

import type { GuardTopic } from "../../types"
import { TopicsEditor } from "./topics-editor"

const seen: { topics: GuardTopic[] } = { topics: [] }
const INSTRUCTION = 'Unvanla hitap etme; "Size bu şekilde hitap edemiyorum" de ve yardım etmeyi sürdür.'

function Harness({ initial = [], target }: { initial?: GuardTopic[]; target?: "profile" | "floor" }) {
  const [topics, setTopics] = useState(initial)
  useEffect(() => {
    seen.topics = topics
  }, [topics])
  return <TopicsEditor topics={topics} max={10} onChange={setTopics} canManage target={target} />
}

const actionOptions = (name: string) =>
  within(screen.getByRole("combobox", { name }))
    .getAllByRole("option")
    .map((o) => o.textContent)

describe("Yasak konular › Yönlendir (KYR)", () => {
  it("profilde Yönlendir seçilince taraf kilitli, talimat istenir; konu talimatla ve yalnızca girdide eklenir", async () => {
    render(<Harness />)
    const user = userEvent.setup()
    expect(actionOptions("Yeni konunun eylemi")).toEqual(["Kapalı", "İşaretle", "Yönlendir", "Engelle"])
    expect(screen.queryByRole("textbox", { name: "Asistana talimat" })).toBeNull()
    await user.selectOptions(screen.getByRole("combobox", { name: "Yeni konunun eylemi" }), "redirect")
    expect(screen.getByRole("checkbox", { name: "Kullanıcı mesajı" })).toBeChecked()
    expect(screen.getByRole("checkbox", { name: "Kullanıcı mesajı" })).toBeDisabled()
    expect(screen.queryByRole("checkbox", { name: "Asistan cevabı" })).toBeNull()
    expect(screen.getByText("Yönlendirme yalnızca kullanıcı mesajında çalışır.")).toBeVisible()

    await user.type(screen.getByRole("textbox", { name: "Konu adı" }), "Unvanla hitap")
    await user.type(
      screen.getByRole("textbox", { name: "Tanım" }),
      "Kullanıcı unvan ya da lakapla hitap edilmek istiyor."
    )
    await user.type(screen.getByRole("textbox", { name: "Asistana talimat" }), "kısa")
    await user.click(screen.getByRole("button", { name: "Konu ekle" }))
    expect(screen.getByText("Talimat 10–500 karakter olmalı.")).toBeInTheDocument()
    expect(seen.topics).toEqual([])

    await user.clear(screen.getByRole("textbox", { name: "Asistana talimat" }))
    await user.type(screen.getByRole("textbox", { name: "Asistana talimat" }), INSTRUCTION)
    await user.click(screen.getByRole("button", { name: "Konu ekle" }))
    expect(seen.topics).toEqual([
      expect.objectContaining({
        label: "Unvanla hitap",
        sides: ["input"],
        action: "redirect",
        instruction: INSTRUCTION,
      }),
    ])
    expect(screen.getByText(INSTRUCTION)).toBeInTheDocument()
  })

  it("başka eylemde talimat alanı yok, konu talimatsız eklenir", async () => {
    render(<Harness />)
    const user = userEvent.setup()
    await user.type(screen.getByRole("textbox", { name: "Konu adı" }), "Rakip fiyatları")
    await user.type(screen.getByRole("textbox", { name: "Tanım" }), "Rakip firmaların ürün fiyatlarını sorma.")
    await user.click(screen.getByRole("button", { name: "Konu ekle" }))
    expect(seen.topics[0]).toMatchObject({ action: "block", sides: ["input", "output"] })
    expect(seen.topics[0]).not.toHaveProperty("instruction")
  })

  it("tabanda Yönlendir seçeneği yok (yeni konu ve kayıtlı konu)", () => {
    const topic: GuardTopic = {
      id: "t-1",
      label: "Rakip",
      description: "Rakip firmaların fiyatları.",
      sides: ["input"],
      action: "block",
    }
    render(<Harness initial={[topic]} target="floor" />)
    expect(actionOptions("Yeni konunun eylemi")).toEqual(["Kapalı", "İşaretle", "Engelle"])
    expect(actionOptions("Rakip eylemi")).toEqual(["Kapalı", "İşaretle", "Engelle"])
  })

  it("kayıtlı konu: talimatsız ya da cevap tarafında Yönlendir seçilemez; talimatlı girdi konusunda seçilir", () => {
    const base = { description: "Rakip firmaların fiyatları.", action: "block" as const }
    render(
      <Harness
        initial={[
          { ...base, id: "t-1", label: "Talimatsız", sides: ["input"] },
          { ...base, id: "t-2", label: "İki taraf", sides: ["input", "output"], instruction: INSTRUCTION },
          { ...base, id: "t-3", label: "Talimatlı", sides: ["input"], instruction: INSTRUCTION },
        ]}
      />
    )
    const redirect = (name: string) =>
      within(screen.getByRole("combobox", { name })).getByRole("option", { name: "Yönlendir" })
    expect(redirect("Talimatsız eylemi")).toBeDisabled()
    expect(redirect("İki taraf eylemi")).toBeDisabled()
    expect(redirect("Talimatlı eylemi")).toBeEnabled()
  })
})
