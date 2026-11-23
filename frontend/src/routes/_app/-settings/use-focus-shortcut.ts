import { useEffect, type RefObject } from "react"

/**
 * Ctrl/⌘+K alana odaklar (WCAG 2.1.4: tek tuş değil). Tarayıcının adres çubuğu araması preventDefault ile açılmaz;
 * başka bir alana yazarken tetiklenmez.
 */
export function useFocusShortcut(ref: RefObject<HTMLElement | null>) {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const typing = e.target instanceof Element && e.target.closest("input, textarea, select, [contenteditable]")
      if (e.key.toLowerCase() !== "k" || !(e.ctrlKey || e.metaKey) || e.altKey || e.shiftKey || typing) return
      e.preventDefault()
      ref.current?.focus()
    }
    window.addEventListener("keydown", onKey)
    return () => window.removeEventListener("keydown", onKey)
  }, [ref])
}
