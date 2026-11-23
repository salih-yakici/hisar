import { renderHook } from "@testing-library/react"
import { afterEach, describe, expect, it, vi } from "vitest"

import { useBrowserNotifications } from "./browser-notifications"

type NoticeItem = NonNullable<Parameters<typeof useBrowserNotifications>[0]>[number]

const item = (id: string): NoticeItem => ({ id, title: "Görevin onayını bekliyor", body: "Sabah taraması" })

function fakeNotification(permission: NotificationPermission) {
  const shown: { title: string; options?: NotificationOptions }[] = []
  class FakeNotification {
    static permission = permission
    static requestPermission = vi.fn(async () => "granted" as NotificationPermission)
    onclick: (() => void) | null = null
    constructor(title: string, options?: NotificationOptions) {
      shown.push({ title, options })
    }
    close() {}
  }
  vi.stubGlobal("Notification", FakeNotification)
  return shown
}

describe("tarayıcı bildirimi", () => {
  afterEach(() => vi.unstubAllGlobals())

  it("ilk liste taban: veri gelmeden taban kurulmaz, sayfa açılınca eskiler için bildirim yok", () => {
    const shown = fakeNotification("granted")
    const { rerender } = renderHook(({ items }) => useBrowserNotifications(items, () => {}), {
      initialProps: { items: undefined as NoticeItem[] | undefined },
    })
    rerender({ items: [item("a")] })
    expect(shown).toHaveLength(0)
    rerender({ items: [item("a"), item("b")] })
    expect(shown.map((x) => x.options?.tag)).toEqual(["b"])
  })

  it("izin varsa yalnızca yeni onay için bir kez bildirim, içerik yok", () => {
    const shown = fakeNotification("granted")
    const { rerender } = renderHook(({ items }) => useBrowserNotifications(items, () => {}), {
      initialProps: { items: [item("a")] as NoticeItem[] | undefined },
    })
    expect(shown).toHaveLength(0)
    rerender({ items: [item("a"), item("b")] })
    rerender({ items: [item("a"), item("b")] })
    expect(shown).toEqual([{ title: "Görevin onayını bekliyor", options: { body: "Sabah taraması", tag: "b" } }])
  })

  it("izin yoksa bildirim yok", () => {
    const shown = fakeNotification("default")
    const { rerender, result } = renderHook(({ items }) => useBrowserNotifications(items, () => {}), {
      initialProps: { items: [] as NoticeItem[] },
    })
    rerender({ items: [item("x")] })
    expect(shown).toHaveLength(0)
    expect(result.current.permission).toBe("default")
  })
})
