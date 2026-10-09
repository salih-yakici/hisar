import { render, screen, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { describe, expect, it, vi } from "vitest"

import type { Conversation } from "@/lib/conversations"
import { groupByDay } from "../grouping"
import { ConversationList } from "./conversation-list"
import { TargetPicker } from "./target-picker"

const NOW = new Date(2026, 9, 10, 15, 0)

function conv(id: string, title: string, updated: Date, kind = "general", name: string | null = "Genel asistan") {
  return {
    id,
    title,
    target_kind: kind,
    target_id: kind === "general" ? null : `a-${id}`,
    target_name: name,
    message_count: 2,
    created_at: updated.toISOString(),
    updated_at: updated.toISOString(),
  } as Conversation
}

const LIST = [
  conv("1", "E-posta taslağı", new Date(2026, 9, 10, 9, 0)),
  conv("2", "İzin sorusu", new Date(2026, 9, 9, 18, 0), "assistant", "İK asistanı"),
  conv("3", "Özet", new Date(2026, 9, 5, 12, 0)),
  conv("4", "Eski", new Date(2026, 7, 1, 12, 0)),
]

describe("Sohbet geçmişi", () => {
  it("güne göre gruplar; boş grup yok", () => {
    expect(groupByDay(LIST, NOW).map((g) => [g.key, g.items.map((c) => c.id)])).toEqual([
      ["today", ["1"]],
      ["yesterday", ["2"]],
      ["week", ["3"]],
      ["older", ["4"]],
    ])
    expect(groupByDay([LIST[0]], NOW).map((g) => g.key)).toEqual(["today"])
  })

  it("hedef adıyla listeler, açar ve siler", async () => {
    const onOpen = vi.fn()
    const onDelete = vi.fn(() => Promise.resolve())
    render(
      <ConversationList
        conversations={LIST}
        loading={false}
        error={null}
        onRetry={() => {}}
        activeId="2"
        onOpen={onOpen}
        onDelete={onDelete}
        onDeleteAll={() => Promise.resolve()}
        now={NOW}
      />
    )
    const nav = screen.getByRole("navigation", { name: "Sohbet geçmişi" })
    expect(within(nav).getByText("Dün")).toBeInTheDocument()
    expect(within(nav).getByText("İK asistanı")).toBeInTheDocument()
    expect(within(nav).getByRole("button", { name: "İzin sorusu,İK asistanı" })).toHaveAttribute("aria-current", "true")
    await userEvent.click(within(nav).getByRole("button", { name: "E-posta taslağı,Genel asistan" }))
    expect(onOpen).toHaveBeenCalledWith(LIST[0])
    await userEvent.click(screen.getByRole("button", { name: "Özet sohbetini sil" }))
    expect(onDelete).toHaveBeenCalledWith("3")
  })

  it("boşken ne olacağını söyler", () => {
    render(
      <ConversationList
        conversations={[]}
        loading={false}
        error={null}
        onRetry={() => {}}
        activeId={null}
        onOpen={() => {}}
        onDelete={() => Promise.resolve()}
        onDeleteAll={() => Promise.resolve()}
      />
    )
    expect(screen.getByText(/Henüz sohbetin yok/)).toBeInTheDocument()
  })
})

describe("Kiminle konuşuyorsun", () => {
  it("genel asistan kapalıysa seçenek yok", () => {
    const { rerender } = render(
      <TargetPicker value="genel" onChange={() => {}} generalEnabled assistants={[{ value: "a1", label: "İK" }]} />
    )
    expect(screen.getAllByRole("option").map((o) => o.textContent)).toEqual(["Genel asistan", "İK"])
    rerender(
      <TargetPicker value="a1" onChange={() => {}} generalEnabled={false} assistants={[{ value: "a1", label: "İK" }]} />
    )
    expect(screen.getAllByRole("option").map((o) => o.textContent)).toEqual(["İK"])
  })
})
