import { render, screen, within } from "@testing-library/react"
import { describe, expect, it } from "vitest"

import { AuthCard, AuthLayout } from "./auth-layout"

/** Panel dışı ekran düzeni (ADR-090 Ek 5): her zaman koyu, tema düğmesi yok, dil seçici var; giriş içeriği kartta. */
describe("AuthLayout", () => {
  it("tema düğmesi yok, dil seçici ve başlık ucu var", () => {
    render(
      <AuthLayout headerEnd={<button type="button">Menü</button>}>
        <p>İçerik</p>
      </AuthLayout>
    )
    expect(screen.queryByRole("button", { name: "Tema" })).toBeNull()
    expect(screen.getByRole("button", { name: "Dil" })).toBeInTheDocument()
    expect(screen.getByRole("button", { name: "Menü" })).toBeInTheDocument()
    expect(screen.getByRole("main")).toHaveTextContent("İçerik")
  })

  it("giriş başlığı kartın içinde", () => {
    render(
      <AuthLayout>
        <AuthCard>
          <h1>Oturum aç</h1>
        </AuthCard>
      </AuthLayout>
    )
    const heading = screen.getByRole("heading", { name: "Oturum aç" })
    const main = screen.getByRole("main")
    expect(within(main).getByRole("heading", { name: "Oturum aç" })).toBe(heading)
    expect(heading.parentElement).not.toBe(main)
  })
})
