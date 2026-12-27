import { useRef } from "react"

/** Düğmesiz (`open` ile denetimli) diyalogda kapanınca odak açan öğeye döner. Radix odağı yalnızca kendi `Trigger`'ına
 * verir, yoksa odak sayfanın başına düşer. Safari tıklanan düğmeye odak vermez: açan öğe bilinmiyorsa (`body`) karışmaz. Sonuç `DialogContent` / `AlertDialogContent`'e yayılır. */
export function useFocusReturn() {
  const opener = useRef<Element | null>(null)
  return {
    onOpenAutoFocus: () => {
      opener.current = document.activeElement
    },
    onCloseAutoFocus: (e: Event) => {
      const target = opener.current
      if (e.defaultPrevented || !(target instanceof HTMLElement) || !target.isConnected) return
      if (target === document.body) return
      e.preventDefault()
      target.focus()
    },
  }
}
