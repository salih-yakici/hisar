import type { ReactNode } from "react"

import { ThemeToggle } from "@/components/shared/theme-toggle"

/** Kiracısı olmayan durumlar (başvuru, bekleme, ret) için sade, ortalanmış düzen. */
export function AuthLayout({ children, headerEnd }: { children: ReactNode; headerEnd?: ReactNode }) {
  return (
    <div className="flex min-h-svh flex-col">
      <header className="flex h-14 items-center gap-2 border-b bg-card px-4">
        <span className="text-[15px] font-medium">Hisar</span>
        <div className="ml-auto flex items-center gap-1">
          <ThemeToggle />
          {headerEnd}
        </div>
      </header>
      <main id="icerik" className="mx-auto flex w-full max-w-lg flex-1 flex-col gap-6 px-4 py-12 sm:px-6">
        {children}
      </main>
    </div>
  )
}
