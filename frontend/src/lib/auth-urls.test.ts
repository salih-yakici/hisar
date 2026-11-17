import { describe, expect, it } from "vitest"

import { loginPageHref, loginUrl, safeNext } from "./auth-urls"

describe("safeNext", () => {
  it("uygulama içi yolu korur", () => {
    expect(safeNext("/collections?x=1")).toBe("/collections?x=1")
  })

  it.each([undefined, "", "https://kotu.example", "//kotu.example", "/\\kotu.example", 42])(
    "dış adres ve geçersiz değer → / (%s)",
    (v) => expect(safeNext(v)).toBe("/")
  )
})

describe("loginUrl (YT1: e-postayla kurum realm'i)", () => {
  it("e-posta girişe eklenir, kayıtta eklenmez", () => {
    expect(loginUrl("/", false, "a+b@kurum.test")).toBe("/api/auth/login?next=%2F&email=a%2Bb%40kurum.test")
    expect(loginUrl("/", true, "a@kurum.test")).toBe("/api/auth/register?next=%2F")
    expect(loginUrl("/x")).toBe("/api/auth/login?next=%2Fx")
  })

  it("giriş ekranı adresi", () => {
    expect(loginPageHref()).toBe("/login")
    expect(loginPageHref("/chat?a=1")).toBe("/login?next=%2Fchat%3Fa%3D1")
  })
})
