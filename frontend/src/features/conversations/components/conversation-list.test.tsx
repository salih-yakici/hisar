import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { render, screen, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { describe, expect, it, vi } from "vitest"

import type { Conversation } from "@/lib/chat/api"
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

describe("Kiminle seçimi", () => {
  const assistants = [
    { id: "a1", slug: "ik", name: "İK", description: "İzin ve bordro" },
    { id: "a2", slug: "zafiyet", name: "Zafiyet etki analizi" },
  ]
  const picker = (value: string, generalEnabled: boolean, onPick = vi.fn()) => (
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { enabled: false } } })}>
      <TargetPicker value={value} generalEnabled={generalEnabled} assistants={assistants} onPick={onPick} />
    </QueryClientProvider>
  )

  it("seçici açık hedefi gösterir; aranır, klavyeyle seçilir; genel asistan önde", async () => {
    const onPick = vi.fn()
    render(picker("general", true, onPick))
    const trigger = screen.getByRole("button", { name: "Kiminle konuşacağını seç" })
    expect(trigger).toHaveTextContent("Genel asistan")
    await userEvent.click(trigger)
    expect(screen.getAllByRole("option").map((o) => o.textContent)).toEqual([
      expect.stringContaining("Genel asistan"),
      "İKİzin ve bordro",
      "Zafiyet etki analizi",
    ])
    await userEvent.type(screen.getByRole("combobox"), "zafıyet")
    expect(screen.getAllByRole("option")).toHaveLength(1)
    await userEvent.keyboard("{Enter}")
    expect(onPick).toHaveBeenCalledWith("a2")
    expect(screen.queryByRole("listbox")).toBeNull()
  })

  it("genel asistan kapalıysa seçenek yok", async () => {
    render(picker("a1", false))
    await userEvent.click(screen.getByRole("button", { name: "Kiminle konuşacağını seç" }))
    expect(screen.queryByRole("option", { name: /Genel asistan/ })).toBeNull()
  })
})
