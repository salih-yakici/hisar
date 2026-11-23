import type { ReactNode } from "react"

import { FabreonMark } from "@/components/shared/fabreon-mark"
import { LanguageSwitcher } from "@/components/shared/language-switcher"
import { ThemeToggle } from "@/components/shared/theme-toggle"

/** Panel dışı ekranlar (karşılama, başvuru, bekleme, ret) için sade, ortalanmış düzen. */
export function AuthLayout({
  children,
  headerEnd,
  wide = false,
}: {
  children: ReactNode
  headerEnd?: ReactNode
  /** Karşılama sayfası gibi tanıtım içeriği için geniş sütun. */
  wide?: boolean
}) {
  return (
    <div className="flex min-h-svh flex-col">
      <header className="flex h-14 items-center gap-2 border-b bg-card px-4">
        <span className="flex items-center gap-2 text-card-title font-semibold tracking-[-0.02em]">
          <FabreonMark size={24} /> Fabreon
        </span>
        <div className="ml-auto flex items-center gap-1">
          <LanguageSwitcher />
          <ThemeToggle />
          {headerEnd}
        </div>
      </header>
      <main
        id="content"
        className={`mx-auto flex w-full flex-1 flex-col gap-6 px-4 py-12 sm:px-6 ${wide ? "max-w-4xl" : "max-w-lg"}`}
      >
        {children}
      </main>
    </div>
  )
}
