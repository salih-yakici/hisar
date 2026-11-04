/**
 * Tarayıcı bildirimi (portal zili): yeni bekleyen onay gelince masaüstüne düşer. Portal sekmesi açıkken çalışır (arka
 * planda da); Web Push yok — o yol bildirimi tarayıcı üreticisinin sunucusundan geçirir, veri binadan çıkar. Metinde
 * yalnızca başlık (görev adı, işlem türü), içerik yok. İzin tarayıcının kendi penceresiyle, kullanıcı isteyince.
 */
import { useCallback, useEffect, useRef, useState } from "react"

export interface NoticeItem {
  id: string
  title: string
  body: string
}

export type NoticePermission = NotificationPermission | "unsupported"

const supported = () => typeof window !== "undefined" && "Notification" in window

/** İlk görülen liste taban sayılır (sayfa açılınca eskiler için bildirim yok); sonra yalnızca yeni kimlikler. */
export function newItems<T extends { id: string }>(seen: Set<string> | null, items: T[]): T[] {
  return seen === null ? [] : items.filter((x) => !seen.has(x.id))
}

export function useBrowserNotifications(items: NoticeItem[] | undefined, onOpen: (id: string) => void) {
  const [permission, setPermission] = useState<NoticePermission>(() =>
    supported() ? Notification.permission : "unsupported"
  )
  const seen = useRef<Set<string> | null>(null)
  const open = useRef(onOpen)
  useEffect(() => {
    open.current = onOpen
  }, [onOpen])

  useEffect(() => {
    if (items === undefined) return // veri gelmeden taban kurulmaz
    const fresh = newItems(seen.current, items)
    seen.current = new Set([...(seen.current ?? []), ...items.map((x) => x.id)])
    if (permission !== "granted") return
    for (const item of fresh) {
      try {
        // tag: aynı onay birden çok sekmede tek bildirim
        const n = new Notification(item.title, { body: item.body, tag: item.id })
        n.onclick = () => {
          window.focus()
          open.current(item.id)
          n.close()
        }
      } catch {
        // bazı tarayıcılar (mobil) sayfadan bildirime izin vermez; zil yine çalışır
      }
    }
  }, [items, permission])

  const request = useCallback(async () => {
    if (!supported()) return
    try {
      setPermission(await Notification.requestPermission())
    } catch {
      setPermission(Notification.permission)
    }
  }, [])

  return { permission, request }
}
