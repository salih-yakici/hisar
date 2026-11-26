import { render, screen, within } from "@testing-library/react"
import { beforeAll, describe, expect, it, vi } from "vitest"

import { SecuritySection } from "./security-section"

// Motion `whileInView` jsdom'da IntersectionObserver ister; görünürlük bu testin konusu değil
beforeAll(() => {
  vi.stubGlobal(
    "IntersectionObserver",
    class {
      observe() {}
      unobserve() {}
      disconnect() {}
      takeRecords() {
        return []
      }
    }
  )
})

describe("karşılama: güvenlik yörüngesi (KT)", () => {
  it("altı madde başlıklı liste, #security bölümü h2'ye bağlı, küre dekoratif", () => {
    const { container } = render(<SecuritySection />)
    const section = container.querySelector("section#security")
    expect(section).not.toBeNull()
    expect(section).toHaveClass("lp-tone-navy")
    const heading = screen.getByRole("heading", { level: 2, name: "Veriniz binadan çıkmaz." })
    expect(section?.getAttribute("aria-labelledby")).toBe(heading.id)
    const items = within(screen.getByRole("list")).getAllByRole("listitem")
    expect(items).toHaveLength(6)
    expect(items.map((li) => within(li).getByRole("heading", { level: 3 }).textContent)).toEqual([
      "Veri Türkiye'de kalır",
      "Kurumlar birbirini göremez",
      "İçerik kaydedilmez",
      "Kişisel veri maskelenir",
      "Frontier modeller kurum kararı",
      "Her işlem denetim kaydında",
    ])
    expect(screen.queryByRole("figure")).toBeNull()
    expect(container.querySelector(".lp-orb")).toHaveAttribute("aria-hidden", "true")
  })
})
