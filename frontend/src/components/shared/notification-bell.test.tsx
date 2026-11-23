import { fireEvent, render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { describe, expect, it, vi } from "vitest"

import { NotificationBell, type BellItem } from "./notification-bell"

const items: BellItem[] = [
  {
    id: "task:1",
    heading: "Görevin onayını bekliyor",
    title: "Sabah zafiyet taraması",
    detail: "Atlassian Cloud · Kayıt aç",
    since: "2026-11-04T09:00:00Z",
  },
]

describe("bildirim zili", () => {
  it("sayıyı gösterir, maddeye tıklayınca açar", async () => {
    const onOpen = vi.fn()
    render(<NotificationBell items={items} onOpen={onOpen} permission="default" onEnableBrowser={() => {}} />)
    const bell = screen.getByRole("button", { name: "Bildirimler: 1 bekleyen" })
    await userEvent.click(bell)
    fireEvent.click(await screen.findByText("Sabah zafiyet taraması"))
    expect(onOpen).toHaveBeenCalledWith("task:1")
  })

  it("boşken ne olacağını söyler; tarayıcı bildirimini açtırır", async () => {
    const enable = vi.fn()
    render(<NotificationBell items={[]} onOpen={() => {}} permission="default" onEnableBrowser={enable} />)
    await userEvent.click(screen.getByRole("button", { name: "Bildirimler" }))
    expect(await screen.findByText(/Bekleyen bir şey yok/)).toBeTruthy()
    fireEvent.click(screen.getByText("Tarayıcı bildirimlerini aç"))
    expect(enable).toHaveBeenCalled()
  })

  it("engelliyse nasıl açılacağını söyler", async () => {
    render(<NotificationBell items={[]} onOpen={() => {}} permission="denied" onEnableBrowser={() => {}} />)
    await userEvent.click(screen.getByRole("button", { name: "Bildirimler" }))
    expect(await screen.findByText(/site ayarlarından izin ver/)).toBeTruthy()
  })
})
