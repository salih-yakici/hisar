import type { ComponentProps } from "react"
import { cn } from "cn"

/**
 * Giriş, başvuru, rıza ve durum sayfalarının başlığı (DNA › Tipografi: sayfa başlığı 600). Uygulama içi sayfalar
 * `PageHeader` kullanır; bu bileşen başlık çubuğu olmayan tek sütunlu sayfalar içindir.
 */
export function AuthHeading({ className, ...props }: ComponentProps<"h1">) {
  return <h1 className={cn("text-2xl font-semibold tracking-tight text-balance", className)} {...props} />
}
