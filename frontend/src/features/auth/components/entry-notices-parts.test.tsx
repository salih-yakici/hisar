import { render, screen } from "@testing-library/react"
import { describe, expect, it } from "vitest"

import { RejectedNotice, SuspendedNotice } from "./entry-notices-parts"

/** Destek bağlantısı koyu giriş zemininde de okunur: metinden yalnızca renkle değil alt çizgiyle ayrılır (ADR-090 Ek 5). */
describe("başvuru bildirimleri: destek bağlantısı", () => {
  it.each([
    ["ret", <RejectedNotice key="r" />],
    ["askı", <SuspendedNotice key="s" tenantName="Acme" />],
  ])("%s bildiriminde destek e-postasına gider ve hep altı çizili", (_, notice) => {
    render(notice)
    const link = screen.getByRole("link")
    expect(link).toHaveAttribute("href", "mailto:destek@hisar.local")
    expect(link).toHaveClass("underline")
  })
})
