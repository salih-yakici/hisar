import type { ReactNode } from "react"

import { FabreonMark } from "@/components/shared/fabreon-mark"
import { LanguageSwitcher } from "@/components/shared/language-switcher"

import "@/brand-theme.css"
import "./auth-layout.css"

/** Panel dışı ekranlar (oturum aç, operatör girişi, başvuru, bekleme, ret) için sade, ortalanmış düzen. Karşılama
 * sayfasının koyu paletinde, kullanıcının portal temasından bağımsız (ADR-090 Ek 5); tema düğmesi yok. */
export function AuthLayout({ children, headerEnd }: { children: ReactNode; headerEnd?: ReactNode }) {
  return (
    <div className="dark landing-theme auth-stage flex min-h-svh flex-col text-foreground">
      <header className="auth-bar flex h-14 items-center gap-2 px-4">
        <span className="flex items-center gap-2 text-card-title font-semibold tracking-[-0.02em]">
          <FabreonMark size={24} /> Fabreon
        </span>
        <div className="ml-auto flex items-center gap-1">
          <LanguageSwitcher />
          {headerEnd}
        </div>
      </header>
      <main id="content" className="mx-auto flex w-full max-w-md flex-1 flex-col gap-6 px-4 py-12 sm:px-6">
        {children}
      </main>
    </div>
  )
}

/** Giriş ekranlarının cam kartı (oturum aç, operatör girişi); içerik kartın içinde alt alta. */
export function AuthCard({ children }: { children: ReactNode }) {
  return <div className="auth-card flex flex-col gap-6 rounded-2xl p-6 sm:p-8">{children}</div>
}
