import { render, screen, within } from "@testing-library/react"
import { beforeAll, describe, expect, it, vi } from "vitest"

import { TASK_LEVELS } from "@/lib/task-levels"

import { AgentsSection } from "./agents-section"
import { SecuritySection } from "./security-section"
import { ServicesSection } from "./services-sections"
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
  it("altı ayrı kart, her biri sektör adı ve çözüm başlığıyla, tek tonda, sektörü ikon taşır", () => {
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
    // Tek ton: sektörü ikon ve sektör adı taşır (ADR-090 Ek 5)
    for (const li of cards) expect((li as HTMLElement).querySelector(".lp-sol-icon svg")).not.toBeNull()
    expect(cards.map((li) => (li as HTMLElement).querySelector(".lp-sol-sector")?.textContent)).toEqual([
      "Bankacılık",
      "Sigorta",
      "Kamu",
      "Üretim",
      "Perakende",
      "Enerji",
    ])
    expect(within(cards[0] as HTMLElement).getByText("Bankacılık")).toBeInTheDocument()
  })
})

describe("karşılama: çerçeve katmanı kartı (CK)", () => {
  it("başlık h3, görsel dekoratif; çerçeve beş servisi sarar, yedi yetenek kenarda", () => {
    render(<ServicesSection />)
    const heading = screen.getByRole("heading", { level: 3, name: "Çerçeve katmanı" })
    const card = heading.closest("li") as HTMLElement
    const viz = card.querySelector("[aria-hidden]") as HTMLElement
    expect(viz).toHaveAttribute("aria-hidden", "true")
    // Görsel erişilebilirlik ağacının dışında: anlamı başlık ve açıklama taşır
    expect(within(card).getByText(/kimlik, kota, maliyet, denetim kaydı, KVKK, guardrail, gözlem/)).toBeInTheDocument()
    // Beş servis ve yedi yetenek görselde görünür metin; üst / alt ayrımı yalnızca rozet kaplarıyla
    for (const name of ["Model Hub", "Inference API", "RAGaaS", "Agent Harness", "Voice Assistants"])
      expect(within(viz).getByText(name)).toBeInTheDocument()
    const edge = (side: string) => within(viz.querySelector(`.lp-frame-badges.${side}`) as HTMLElement)
    for (const c of ["Kimlik", "Kota", "Maliyet", "Denetim kaydı"]) expect(edge("top").getByText(c)).toBeInTheDocument()
    for (const c of ["KVKK", "Guardrail", "Gözlem"]) expect(edge("bottom").getByText(c)).toBeInTheDocument()
  })
})

describe("karşılama: Agent Harness (KH)", () => {
  it("h2'ye bağlı bölüm; şema okuma sırasında, Studio dört adım, iz beş satır, kademeler üründen, dört şablon", () => {
    const { container } = render(<AgentsSection />)
    const section = container.querySelector("section#agents")
    const heading = screen.getByRole("heading", {
      level: 2,
      name: "Agent'ınızı kurun, sistemlerinize bağlayın, güvenle çalıştırın.",
    })
    expect(section?.getAttribute("aria-labelledby")).toBe(heading.id)
    const items = (list: HTMLElement) => within(list).getAllByRole("listitem")

    const triggers = screen.getByRole("list", { name: "Tetikleyici" })
    expect(items(triggers).map((li) => li.querySelector(".font-medium")?.textContent)).toEqual([
      "Sohbet",
      "API",
      "Zamanlanmış",
      "Olay",
    ])
    const tools = screen.getByRole("list", { name: "Araçlar ve bağlantılar" })
    expect(items(tools).map((li) => li.querySelector(".font-medium")?.textContent)).toEqual([
      "MCP sunucuları",
      "REST API",
      "Doküman arama",
      "Kod sandbox'ı",
      "Tarayıcı oturumu",
      "Alt asistanlar",
    ])

    const studio = screen.getByRole("heading", { level: 3, name: "Agent Studio" }).parentElement?.nextElementSibling
    expect(items(studio as HTMLElement).map((li) => li.querySelector(".text-lg")?.textContent)).toEqual([
      "Kur",
      "Dene",
      "Ölç",
      "Yayınla",
    ])

    const traceCard = screen.getByRole("heading", { level: 3, name: "Her adım koşu izinde" }).closest(".lp-ah-panel")
    expect(within(traceCard as HTMLElement).getByText("Örnek koşu")).toBeInTheDocument()
    expect(items(within(traceCard as HTMLElement).getByRole("list"))).toHaveLength(5)

    const levelCard = screen
      .getByRole("heading", { level: 3, name: "Otonom görevler, kademe kademe" })
      .closest(".lp-ah-panel")
    expect([...(levelCard as HTMLElement).querySelectorAll(".lp-ah-level")].map((el) => el.textContent)).toEqual(
      Object.values(TASK_LEVELS)
    )

    const templates = screen.getByRole("heading", { level: 3, name: "Hazır asistan şablonları" }).nextElementSibling
    expect(items(templates as HTMLElement)).toHaveLength(4)
    expect(within(section as HTMLElement).queryByText("Yakında")).toBeNull()

    expect(container.querySelector("svg[viewBox='0 0 100 100']")).toHaveAttribute("aria-hidden", "true")
    expect(screen.queryByRole("figure")).toBeNull()
  })
})
