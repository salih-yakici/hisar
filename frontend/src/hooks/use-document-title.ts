import { useEffect } from "react"

/** Sekme başlığı bulunulan sayfayı söyler (Vercel › Content: `<title>` bağlamla eşleşir). Marka: Fabreon (ADR-090 eki). */
export function useDocumentTitle(title: string, brand = "Fabreon") {
  useEffect(() => {
    document.title = `${title} · ${brand}`
  }, [title, brand])
}
