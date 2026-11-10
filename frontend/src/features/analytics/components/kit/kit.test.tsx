/** Analitik ortak bileşenleri: bulgu kartları (yoksa görünmez, en çok üç, tıklanınca detay), gösterge kartı (değişim
 * metni), sıralı çubuk (düşük olan metinle işaretli, seçilir), halka (oran ve seçim), konu blokları (beşten fazlası
 * "Diğer"), detay başlığı (yol satırı, süzgeç kaldırma), grafik kartı (tek seride açıklama yok). */
import { fireEvent, render, screen } from "@testing-library/react"
import { describe, expect, it, vi } from "vitest"

import { ChartCard } from "./chart-card"
import { Donut } from "./donut"
import { DrillHeader } from "./drill-header"
import { InsightCards } from "./insight-cards"
import { KpiTile } from "./kpi-tile"
import { RankBars } from "./rank-bars"
import { TopicBlocks } from "./topic-blocks"

describe("analitik ortak bileşenleri", () => {
  it("bulgu kartları: yoksa görünmez, en çok üç, eylem detaya gider", () => {
    const { container, rerender } = render(<InsightCards items={[]} />)
    expect(container.innerHTML).toBe("")
    const go = vi.fn()
    const items = ["a", "b", "c", "d"].map((id) => ({ id, tone: "info" as const, title: `Başlık ${id}`, text: "x" }))
    rerender(<InsightCards items={[{ ...items[0], action: { label: "Gör", onSelect: go } }, ...items.slice(1)]} />)
    expect(screen.getAllByRole("listitem")).toHaveLength(3)
    fireEvent.click(screen.getByRole("button", { name: /Başlık a/ }))
    expect(go).toHaveBeenCalled()
  })

  it("gösterge kartı ve sıralı çubuk", () => {
    const pick = vi.fn()
    render(
      <>
        <KpiTile label="Aktif kullanıcı" value="142" delta={{ text: "+12 kişi", tone: "good" }} spark={[1, 2, 3]} />
        <RankBars
          label="Asistanlar"
          rows={[
            { key: "a", label: "İK", value: 90, display: "%90" },
            { key: "b", label: "Sözleşme", value: 70, display: "%70", low: true, onSelect: pick },
          ]}
          max={100}
          target={0.9}
        />
      </>
    )
    expect(screen.getByText("+12 kişi")).toBeInTheDocument()
    expect(screen.getByText("ortalamanın altında")).toBeInTheDocument()
    fireEvent.click(screen.getByRole("button", { name: /Sözleşme/ }))
    expect(pick).toHaveBeenCalled()
  })

  it("halka: oran ve dilim seçimi", () => {
    const pick = vi.fn()
    render(
      <Donut
        label="Sonuç"
        center="%87"
        centerLabel="cevaplandı"
        slices={[
          { key: "ok", label: "Cevaplandı", value: 87, color: "green" },
          { key: "nf", label: "Bulunamadı", value: 9, color: "orange", onSelect: pick },
          { key: "err", label: "Hata", value: 4, color: "red" },
        ]}
      />
    )
    expect(screen.getByRole("img", { name: "Sonuç" })).toBeInTheDocument()
    fireEvent.click(screen.getByRole("button", { name: /Bulunamadı/ }))
    expect(pick).toHaveBeenCalled()
  })

  it("konu blokları: beşten fazlası Diğer", () => {
    render(
      <TopicBlocks
        label="Konular"
        blocks={Array.from({ length: 7 }, (_, i) => ({ key: String(i), label: `Konu ${i}`, count: 70 - i * 5 }))}
      />
    )
    expect(screen.getAllByRole("listitem")).toHaveLength(6)
    expect(screen.getByText("Diğer 2 konu")).toBeInTheDocument()
  })

  it("detay başlığı ve grafik kartı", () => {
    const back = vi.fn()
    const remove = vi.fn()
    render(
      <>
        <DrillHeader
          crumbs={[{ label: "Genel bakış", onSelect: back }, { label: "Bulunamadı" }]}
          title="1.451 soru kaynak bulamadı"
          chips={[{ key: "r", label: "Sonuç: bulunamadı", onRemove: remove }]}
        />
        <ChartCard id="c" title="Kullanım" takeaway="Sohbet ana kanal." legend={[{ label: "Tek", color: "blue" }]}>
          <div />
        </ChartCard>
      </>
    )
    fireEvent.click(screen.getByRole("button", { name: "Genel bakış" }))
    fireEvent.click(screen.getByRole("button", { name: "Süzgeci kaldır: Sonuç: bulunamadı" }))
    expect(back).toHaveBeenCalled()
    expect(remove).toHaveBeenCalled()
    expect(screen.queryByText("Tek")).toBeNull()
    expect(screen.getByText("Sohbet ana kanal.")).toBeInTheDocument()
  })
})
