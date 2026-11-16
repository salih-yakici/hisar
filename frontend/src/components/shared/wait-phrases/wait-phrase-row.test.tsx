import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { describe, expect, it, vi } from "vitest"

import { WaitPhraseRow } from "./wait-phrase-row"

const props = { pending: false, error: null, canEdit: true }

describe("bekleme ifadesi satırı", () => {
  it("kurum ekranı: varsayılanı gösterir, boş alan varsayılana kalır, satırlar cümle olur", async () => {
    const onSave = vi.fn(() => Promise.resolve())
    render(
      <ul>
        <WaitPhraseRow
          {...props}
          kind="documents"
          status={null}
          phrases={null}
          fallback={{ status: "Belgelerde arıyor", phrases: ["Belgelere bakıyorum."] }}
          onSave={onSave}
        />
      </ul>
    )
    expect(screen.getByText("Belgelerde arıyor…")).toBeInTheDocument()
    expect(screen.getByText(/“Belgelere bakıyorum.”/)).toBeInTheDocument()
    expect(screen.queryByRole("button", { name: "Varsayılana dön" })).not.toBeInTheDocument()
    await userEvent.click(screen.getByRole("button", { name: "Düzenle" }))
    await userEvent.type(
      screen.getByLabelText("Sesli cümleler (her satıra bir tane)"),
      "Dosyalara bakıyorum.{enter}{enter} Hemen "
    )
    await userEvent.click(screen.getByRole("button", { name: "Kaydet" }))
    expect(onSave).toHaveBeenCalledWith(null, ["Dosyalara bakıyorum.", "Hemen"])
  })

  it("ses türünde durum satırı yok; kurumun ifadesinde varsayılana dönülür; yetkisiz düzenleyemez", async () => {
    const onReset = vi.fn(() => Promise.resolve())
    const { rerender } = render(
      <ul>
        <WaitPhraseRow
          {...props}
          kind="silence"
          status={null}
          phrases={["Hâlâ orada mısınız?"]}
          fallback={{ status: null, phrases: ["Orada mısınız?"] }}
          custom
          onSave={vi.fn()}
          onReset={onReset}
        />
      </ul>
    )
    expect(screen.getByText("Yalnızca ses")).toBeInTheDocument()
    await userEvent.click(screen.getByRole("button", { name: "Varsayılana dön" }))
    expect(onReset).toHaveBeenCalled()
    await userEvent.click(screen.getByRole("button", { name: "Düzenle" }))
    expect(screen.queryByLabelText("Yazı modunda durum satırı")).not.toBeInTheDocument()
    rerender(
      <ul>
        <WaitPhraseRow {...props} canEdit={false} kind="silence" status={null} phrases={["x"]} onSave={vi.fn()} />
      </ul>
    )
    expect(screen.queryByRole("button", { name: "Düzenle" })).not.toBeInTheDocument()
  })
})
