import { useEffect } from "react"

/** Sekme başlığı bulunulan sayfayı söyler (Vercel › Content: `<title>` bağlamla eşleşir). */
export function useDocumentTitle(title: string) {
  useEffect(() => {
    document.title = `${title} · Hisar`
  }, [title])
}
