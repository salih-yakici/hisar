import { render, screen, within } from "@testing-library/react"
import { beforeAll, describe, expect, it, vi } from "vitest"

import { SecuritySection } from "./security-section"
import { SolutionsSection } from "./solutions-section"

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

describe("karşılama: sektör kartları (KT)", () => {
  it("altı ayrı kart, her biri sektör adı ve çözüm başlığıyla, kendi tonunda", () => {
    const { container } = render(<SolutionsSection />)
    expect(container.querySelector("section#solutions")).toHaveClass("lp-tone-violet")
    const cards = [...container.querySelectorAll("li.lp-sol")]
    expect(cards).toHaveLength(6)
    expect(cards.map((li) => within(li as HTMLElement).getByRole("heading", { level: 3 }).textContent)).toEqual([
      "Kredi başvurusu ön inceleme",
      "Hasar dosyası özeti",
      "Mevzuat ve resmî yazışma",
      "Bakım ve arıza bilgisi",
      "Müşteri talebi yönlendirme",
      "Saha raporu ve iş emri",
    ])
    expect(cards.map((li) => [...li.classList].find((c) => c.startsWith("lp-sol-")))).toEqual([
      "lp-sol-teal",
      "lp-sol-lime",
      "lp-sol-violet",
      "lp-sol-orange",
      "lp-sol-magenta",
      "lp-sol-blue",
    ])
    expect(within(cards[0] as HTMLElement).getByText("Bankacılık")).toBeInTheDocument()
  })
})
