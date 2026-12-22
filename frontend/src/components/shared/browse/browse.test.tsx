import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { describe, expect, it, vi } from "vitest"
import { matches } from "@/lib/text-search"
import { Browse, optionsOf } from "./browse"

/** İlk sayfadaki kart sayısı; "daha fazla göster" bir sayfa daha açar. */
const PAGE = 24
const items = Array.from({ length: PAGE + 3 }, (_, i) => ({ id: `s${i}`, name: `Skill ${i}` }))

describe("göz atma düzeni", () => {
  it("arama Türkçe harf ve aksan duyarsız, her sözcük geçmeli", () => {
    expect(matches("ıs dIŞ", "İş dışı yazışma")).toBe(true)
    expect(matches("jira rapor", "Jira kaydı")).toBe(false)
    expect(matches("  ", "her şey")).toBe(true)
  })

  it("süzgeç seçenekleri veriden, sayılarıyla, Tümü önde", () => {
    expect(optionsOf(["Güvenlik", "Biçim", "Güvenlik", ""], "Tümü")).toEqual([
      { value: "", label: "Tümü", count: 4 },
      { value: "Biçim", label: "Biçim", count: 1 },
      { value: "Güvenlik", label: "Güvenlik", count: 2 },
    ])
  })

  it("ilk sayfa, daha fazla göster, öncü kart; çip seçimi çağırana", async () => {
    const onChange = vi.fn()
    render(
      <Browse
        label="Liste"
        items={items}
        keyOf={(x) => x.id}
        renderCard={(x) => <span>{x.name}</span>}
        lead={<span>Kendi skill'ini yaz</span>}
        search={{ value: "", onChange: () => {}, label: "Ara", placeholder: "Ara" }}
        filters={[
          {
            id: "kind",
            label: "Tür",
            value: "",
            onChange,
            options: [
              { value: "", label: "Tümü" },
              { value: "task", label: "Görev" },
              { value: "format", label: "Biçim" },
            ],
          },
        ]}
        empty="Yok"
        onClear={() => {}}
      />
    )
    expect(screen.getAllByRole("listitem")).toHaveLength(PAGE + 1)
    await userEvent.click(screen.getByRole("button", { name: "Daha fazla göster (3)" }))
    expect(screen.getAllByRole("listitem")).toHaveLength(PAGE + 4)
    await userEvent.click(screen.getByRole("radio", { name: "Görev" }))
    expect(onChange).toHaveBeenCalledWith("task")
  })

  it("arama, süzgeç ve sıralama yoksa araç çubuğu yok; son hücre kartlardan sonra, sonuç boşken yok", () => {
    const { rerender } = render(
      <Browse
        label="Liste"
        items={items.slice(0, 1)}
        keyOf={(x) => x.id}
        renderCard={(x) => <span>{x.name}</span>}
        trail={<span>Yakında</span>}
        trailWide
        empty="Yok"
        onClear={() => {}}
      />
    )
    expect(screen.queryByRole("searchbox")).toBeNull()
    expect(screen.queryByText("1 sonuç")).toBeNull()
    const cells = screen.getAllByRole("listitem")
    expect(cells.map((c) => c.textContent)).toEqual(["Skill 0", "Yakında"])
    expect(cells[1]).toHaveClass("xl:col-span-2")
    rerender(
      <Browse
        label="Liste"
        items={[]}
        keyOf={(x: { id: string }) => x.id}
        renderCard={() => null}
        trail={<span>Yakında</span>}
        empty="Yok"
        onClear={() => {}}
      />
    )
    expect(screen.queryByText("Yakında")).toBeNull()
    expect(screen.getByText("Yok")).toBeInTheDocument()
  })
})
