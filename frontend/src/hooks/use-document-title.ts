import { useEffect } from "react"

/** Sekme başlığı bulunulan sayfayı söyler (Vercel › Content: `<title>` bağlamla eşleşir). Karşılama sayfası kamuya
 * açık marka adını (Fabreon) verir; portalın geri kalanı şimdilik Hisar (ADR-090 eki). */
export function useDocumentTitle(title: string, brand = "Hisar") {
  useEffect(() => {
    document.title = `${title} · ${brand}`
  }, [title, brand])
}
